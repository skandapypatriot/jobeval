"""Nemotron-3.5-Super-VL vision-language model service for PDF drawing analysis.

Sends rendered PDF page images to NVIDIA NIM Nemotron-3.5-Super-VL-120B-A12B
via the chat/completions endpoint with image content.  The model returns
structured JSON with dimensions, features, material/qualification standards,
and other engineering specs extracted directly from the drawing images.

This replaces Tesseract OCR which cannot reliably read engineering drawings.
"""

from __future__ import annotations

import base64
import json
import logging
import re
import time
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF
import httpx

from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

# Nemotron-3.5-Super-VL-120B-A12B system prompt for engineering drawing extraction.
# The model is asked to return strict JSON only.
_VLM_SYSTEM_PROMPT = """You are a precision engineering drawing analyst. You receive images of
engineering drawings (PDF pages rendered as images). Your job is to extract ALL
technical specifications visible in the drawing and return them as strict JSON.

Return ONLY valid JSON with these keys (no markdown fences, no prose):

{
  "dimensions": [
    {
      "id": "D-001",
      "type": "linear | diameter | radius | depth | thread | chamfer | fillet_radius | angular",
      "value": <number or null>,
      "unit": "mm | inch",
      "text": "<exact text as it appears on the drawing>",
      "tolerance": {"upper": <number>, "lower": <number>, "text": "<tolerance text>"} or null,
      "feature": "<feature name this dimension applies to, e.g. 'Overall Length', 'Hole Diameter'>",
      "location": "<where on the drawing this appears>"
    }
  ],
  "notes": [
    {
      "id": "N-001",
      "text": "<exact note text>",
      "category": "material | finish | gdt | tolerance | general | manufacturing",
      "location": "<where on the drawing>"
    }
  ],
  "gdt": [
    {
      "id": "G-001",
      "type": "flatness | straightness | circularity | cylindricity | parallelism | perpendicularity | angularity | position | concentricity | symmetry | circular_runout | total_runout",
      "value": <number or null>,
      "datums": ["A", "B", ...] or [],
      "text": "<exact GD&T text>",
      "location": "<where on the drawing>"
    }
  ],
  "title_block": {
    "part_number": "<string or null>",
    "revision": "<string or null>",
    "material": "<string or null>",
    "finish": "<string or null>",
    "title": "<string or null>",
    "scale": "<string or null>",
    "drawn_by": "<string or null>",
    "date": "<string or null>"
  },
  "material_specification": {
    "material_name": "<string or null>",
    "grade": "<string or null>",
    "standard": "<ASTM | AISI | SAE | ISO | DIN | other or null>",
    "qualification_standard": "<e.g. 'ASTM B221', 'AMS-QQ-A-200', 'MIL-STD-...' or null>",
    "heat_treatment": "<string or null>",
    "hardness": "<string or null>"
  },
  "general_tolerance": {
    "value": <number or null>,
    "unit": "mm | inch",
    "text": "<exact general tolerance text, e.g. '±0.1', 'ISO 2768-m', 'UNLESS OTHERWISE SPECIFIED ±0.5'>",
    "applies_to": "entire_part",
    "location": "<where on the drawing this tolerance note appears>"
  },
  "units_detected": "mm | inch | mixed",
  "page_number": <integer>,
  "confidence": <0.0 to 1.0>,
  "extraction_method": "nemotron_35_super_vl"
}

CRITICAL RULES:
- Extract EVERY dimension visible on the drawing, including overall length/width/height, hole diameters, thread callouts, depths, chamfers, fillets, radii, angles.
- UNIT DETECTION: Look for unit indicators on the drawing. Check for "mm", "IN", "\"", "INCH", "METRIC", "IMPERIAL", or note text like "DIMENSIONS ARE IN INCHES" or "ALL DIMENSIONS IN MM". If no explicit unit is found, infer from typical value ranges (values > 25 are likely mm, values < 25 with decimals are likely inches). Set unit per-dimension and units_detected accordingly.
- Convert ALL dimension and tolerance values to METRIC (mm) for the "value" field. If source is inches, multiply by 25.4. If already mm, keep as-is. Record the original unit in the "unit" field.
- units_detected should reflect the drawing's primary unit system ("mm", "inch", or "mixed").
- tolerance values must also be converted to mm.
- GENERAL TOLERANCE: If the drawing has a general tolerance note (e.g., "±0.1", "UNLESS OTHERWISE SPECIFIED ±0.5", "ISO 2768-m", "TOLERANCE ±0.2mm"), populate general_tolerance with the value, unit, text, applies_to="entire_part", and location. This tolerance applies to the ENTIRE part unless overridden by a specific dimension tolerance.
- If material is specified anywhere (title block, notes, material callout), populate material_specification with the material name, grade, standard, qualification_standard, heat_treatment, and hardness.
- If qualification standards like ASTM, AMS, MIL-STD, SAE, ISO, DIN are mentioned anywhere, capture them in material_specification.qualification_standard.
- For GD&T symbols, extract the type, value (converted to mm), datum references, and exact text.
- value should be null if no number can be read, but always include the text field.
- tolerance: if ± tolerance is shown, split into upper and lower. If bilateral like ±0.1, upper=0.1, lower=-0.1. Convert to mm.
- Do NOT invent dimensions. If something is not clearly visible, use null for value but still record the text.
- Return valid JSON only. Do not wrap in markdown code blocks.
- confidence: your overall confidence in this extraction (0.0-1.0).
"""


class NemotronVLMService:
    """Vision-language model client for engineering drawing extraction.

    Uses NVIDIA NIM Nemotron-3.5-Super-VL-120B-A12B via the chat/completions
    endpoint with image content (base64-encoded PNG of each PDF page).
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        self.api_key = self.settings.NVIDIA_NIM_API_KEY
        self.base_url = self.settings.NVIDIA_NIM_BASE_URL.rstrip("/")
        self.model = self.settings.NVIDIA_NIM_MODEL
        self.timeout = self.settings.NVIDIA_NIM_TIMEOUT
        self.max_retries = self.settings.LLM_MAX_RETRIES

    def is_available(self) -> bool:
        """Whether the VLM service can be used (API key configured)."""
        return bool(self.api_key)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _render_pdf_pages_to_images(self, pdf_path: Path, dpi: int = 150) -> list[tuple[int, str]]:
        """Render each PDF page to a base64-encoded PNG image.

        Returns list of (page_number, base64_png) tuples.
        """
        images: list[tuple[int, str]] = []
        document = fitz.open(str(pdf_path))
        try:
            for page_index, page in enumerate(document):
                page_number = page_index + 1
                mat = fitz.Matrix(dpi / 72, dpi / 72)
                pix = page.get_pixmap(matrix=mat)
                png_bytes = pix.tobytes("png")
                b64 = base64.b64encode(png_bytes).decode("ascii")
                images.append((page_number, b64))
        finally:
            document.close()
        return images

    async def analyze_drawing_pages(
        self,
        pdf_path: Path,
        page_numbers: list[int] | None = None,
    ) -> dict[str, Any]:
        """Analyze PDF drawing pages with Nemotron-3.5-Super-VL.

        Returns a dict with the extracted drawing specifications as JSON,
        plus metadata about the extraction.
        """
        if not self.is_available():
            return {
                "error": "NVIDIA NIM API key not configured",
                "extraction_method": "nemotron_35_super_vl",
                "available": False,
            }

        images = self._render_pdf_pages_to_images(pdf_path)
        if page_numbers is not None:
            images = [(pn, b64) for pn, b64 in images if pn in page_numbers]

        if not images:
            return {
                "error": "No PDF pages found to analyze",
                "extraction_method": "nemotron_35_super_vl",
                "available": True,
            }

        # Analyze each page and merge results.
        all_results: list[dict[str, Any]] = []
        for page_number, b64_png in images:
            result = await self._analyze_single_page(page_number, b64_png)
            all_results.append(result)

        # Merge per-page results into a single drawing specification.
        merged = self._merge_results(all_results)
        merged["extraction_method"] = "nemotron_35_super_vl"
        merged["available"] = True
        merged["pages_analyzed"] = [pn for pn, _ in images]
        return merged

    async def _analyze_single_page(
        self,
        page_number: int,
        b64_png: str,
    ) -> dict[str, Any]:
        """Send one page image to Nemotron VLM and parse the JSON response."""
        data_uri = f"data:image/png;base64,{b64_png}"

        user_content = [
            {
                "type": "text",
                "text": f"Extract all engineering specifications from this drawing page (page {page_number}). Return strict JSON only.",
            },
            {
                "type": "image_url",
                "image_url": {"url": data_uri},
            },
        ]

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": _VLM_SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0.1,
            "max_tokens": 8192,
        }

        last_error: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    full_url = f"{self.base_url}/chat/completions"
                    response = await client.post(
                        full_url,
                        headers=self._headers(),
                        json=payload,
                    )
                    response.raise_for_status()
                    data = response.json()

                message = data["choices"][0]["message"]
                # Nemotron-3.5-Super-VL is a reasoning model: content may be
                # null and the actual text is in reasoning_content.
                content = message.get("content") or message.get("reasoning_content") or ""

                parsed = None
                # Try direct JSON parse
                try:
                    parsed = json.loads(content)
                except (json.JSONDecodeError, TypeError):
                    pass
                # Try extracting JSON from markdown code fences
                if parsed is None:
                    import re
                    fence_match = re.search(
                        r"```(?:json)?\s*\n(.*?)\n```", content, re.DOTALL
                    )
                    if fence_match:
                        try:
                            parsed = json.loads(fence_match.group(1))
                        except json.JSONDecodeError:
                            pass
                # Try extracting a JSON object from the text (greedy match)
                if parsed is None:
                    json_match = re.search(r"\{.*\}", content, re.DOTALL)
                    if json_match:
                        try:
                            parsed = json.loads(json_match.group(0))
                        except json.JSONDecodeError:
                            pass
                # If all parsing failed, try to extract individual objects
                # from truncated JSON (model output may be cut off mid-stream)
                if parsed is None:
                    parsed = self._extract_from_truncated_json(content)
                # If still nothing, store raw text
                if parsed is None:
                    parsed = {"_raw_text": content, "_parse_error": True}

                parsed["page_number"] = page_number
                parsed["extraction_method"] = "nemotron_35_super_vl"
                return parsed

            except (httpx.HTTPError, json.JSONDecodeError) as exc:
                last_error = exc
                logger.warning(
                    "Nemotron VLM attempt %d failed for page %d: %s",
                    attempt + 1,
                    page_number,
                    exc,
                )
                if attempt < self.max_retries - 1:
                    await __import__("asyncio").sleep(1 * (attempt + 1))
                continue
            except Exception as exc:  # pylint: disable=broad-except
                last_error = exc
                logger.exception(
                    "Unexpected Nemotron VLM error for page %d", page_number
                )
                break

        return {
            "error": str(last_error) if last_error else "Unknown error",
            "page_number": page_number,
            "extraction_method": "nemotron_35_super_vl",
            "available": True,
        }

    @staticmethod
    def _merge_results(results: list[dict[str, Any]]) -> dict[str, Any]:
        """Merge per-page VLM results into a single drawing specification."""
        merged: dict[str, Any] = {
            "dimensions": [],
            "notes": [],
            "gdt": [],
            "title_block": {},
            "material_specification": {},
            "general_tolerance": {},
            "units_detected": "mm",
            "confidence": 0.0,
            "extraction_method": "nemotron_35_super_vl",
        }

        confidences: list[float] = []
        for result in results:
            if result.get("error"):
                continue
            for key in ("dimensions", "notes", "gdt"):
                items = result.get(key) or []
                if isinstance(items, list):
                    for item in items:
                        if isinstance(item, dict):
                            item = NemotronVLMService._convert_to_metric(item)
                        merged[key].append(item)
            tb = result.get("title_block") or {}
            if isinstance(tb, dict) and tb:
                # Merge title block, first non-null value wins.
                for k, v in tb.items():
                    if v and k not in merged["title_block"]:
                        merged["title_block"][k] = v
            ms = result.get("material_specification") or {}
            if isinstance(ms, dict) and ms:
                for k, v in ms.items():
                    if v and k not in merged["material_specification"]:
                        merged["material_specification"][k] = v
            gt = result.get("general_tolerance") or {}
            if isinstance(gt, dict) and gt:
                # First non-null general tolerance wins (applies to entire part)
                merged_gt = dict(gt)
                # Convert general_tolerance value to mm if source unit is inch
                if merged_gt.get("unit") == "inch" and isinstance(merged_gt.get("value"), (int, float)):
                    merged_gt["value"] = round(merged_gt["value"] * 25.4, 3)
                    merged_gt["unit"] = "mm"
                for k, v in merged_gt.items():
                    if v and k not in merged["general_tolerance"]:
                        merged["general_tolerance"][k] = v
            units = result.get("units_detected")
            if units and units != "mixed":
                merged["units_detected"] = units
            conf = result.get("confidence")
            if isinstance(conf, (int, float)):
                confidences.append(float(conf))

        if confidences:
            merged["confidence"] = round(sum(confidences) / len(confidences), 2)
        else:
            merged["confidence"] = 0.0

        return merged

    @staticmethod
    def _convert_to_metric(item: dict[str, Any]) -> dict[str, Any]:
        """Convert a dimension/GDT item from inches to millimeters."""
        item = dict(item)
        unit = item.get("unit", "mm")
        value = item.get("value")
        if unit == "inch" and isinstance(value, (int, float)):
            item["value"] = round(value * 25.4, 3)
            item["unit"] = "mm"
            item["_converted_from_inch"] = True
        # Convert tolerance values too
        tolerance = item.get("tolerance")
        if isinstance(tolerance, dict):
            for key in ("upper", "lower"):
                val = tolerance.get(key)
                if isinstance(val, (int, float)) and unit == "inch":
                    tolerance[key] = round(val * 25.4, 3)
            tolerance["unit"] = "mm"
        return item

    @staticmethod
    def _extract_from_truncated_json(content: str) -> dict[str, Any] | None:
        """Try to extract individual objects from truncated JSON output.

        When the model output is cut off mid-stream, the JSON is incomplete.
        This method attempts to recover complete dimension/note/GDT objects
        by finding complete { ... } blocks within the text.
        """
        import re

        result: dict[str, Any] = {
            "dimensions": [],
            "notes": [],
            "gdt": [],
            "title_block": {},
            "material_specification": {},
            "units_detected": "mm",
            "confidence": 0.0,
            "_parse_error": True,
            "_raw_text": content[:500] if content else "",
        }

        # Split on }, to find individual objects in arrays
        # Each complete object ends with }, followed by , or ]
        for key, id_prefix in (
            ("dimensions", "D-"),
            ("notes", "N-"),
            ("gdt", "G-"),
        ):
            # Find all occurrences of "id": "<prefix>-..." and try to
            # extract the complete object starting from the nearest {
            for id_match in re.finditer(
                r'"id"\s*:\s*"' + re.escape(id_prefix) + r'[^"]*"', content
            ):
                start = content.rfind("{", 0, id_match.start())
                if start < 0:
                    continue
                # Find the matching closing brace by tracking depth
                depth = 0
                end = -1
                for i in range(start, len(content)):
                    if content[i] == "{":
                        depth += 1
                    elif content[i] == "}":
                        depth -= 1
                        if depth == 0:
                            end = i + 1
                            break
                if end < 0:
                    continue
                obj_text = content[start:end]
                try:
                    obj = json.loads(obj_text)
                    if isinstance(obj, dict):
                        result[key].append(obj)
                except json.JSONDecodeError:
                    continue

        # Try to extract title_block
        tb_match = re.search(
            r'"title_block"\s*:\s*(\{.*?\})(?=,\s*")', content, re.DOTALL
        )
        if tb_match:
            try:
                result["title_block"] = json.loads(tb_match.group(1))
            except json.JSONDecodeError:
                pass

        # Try to extract material_specification
        ms_match = re.search(
            r'"material_specification"\s*:\s*(\{.*?\})(?=,\s*")',
            content,
            re.DOTALL,
        )
        if ms_match:
            try:
                result["material_specification"] = json.loads(ms_match.group(1))
            except json.JSONDecodeError:
                pass

        # Only return if we found something useful
        if (
            result["dimensions"]
            or result["notes"]
            or result["gdt"]
            or result["title_block"]
            or result["material_specification"]
        ):
            return result
        return None
