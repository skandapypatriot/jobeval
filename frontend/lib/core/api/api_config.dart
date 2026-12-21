class ApiConfig {
  final String baseUrl;
  final Duration connectTimeout;
  final Duration receiveTimeout;
  final Duration sendTimeout;

  const ApiConfig({
    this.baseUrl = 'http://127.0.0.1:8000',
    this.connectTimeout = const Duration(seconds: 10),
    this.receiveTimeout = const Duration(seconds: 300),
    this.sendTimeout = const Duration(seconds: 300),
  });
}
