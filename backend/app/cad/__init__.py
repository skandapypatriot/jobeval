"""Server-side CAD import and GLB conversion services.

Import the concrete modules (``app.cad.converter``, ``app.cad.cache``, and so
on) at the call site.  Keeping this package initializer lightweight avoids
loading OCP/trimesh in processes that only need unrelated API routes.
"""
