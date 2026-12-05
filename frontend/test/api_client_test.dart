import 'package:flutter_test/flutter_test.dart';
import 'package:jobeval/core/api/api_client.dart';

import 'support/mock_api.dart';

void main() {
  test('getEstimate unwraps the latest snapshot from the history wrapper',
      () async {
    final adapter = MockApiAdapter((options) {
      if (options.path == '/projects/p1/estimate') {
        return const MockResponse(200, {
          'project_id': 'p1',
          'items': [
            {'id': 'older', 'total': 10},
          ],
          'estimates': [
            {'id': 'older', 'total': 10},
          ],
          'latest': {
            'id': 'newest',
            'total': 1234,
            'lines': <Object>[],
          },
          'total': 1,
        });
      }
      return const MockResponse(404, {'detail': 'not found'});
    });
    final api = ApiClient(dio: mockDio(adapter));

    final estimate = await api.getEstimate('p1');

    expect(estimate['id'], 'newest');
    expect(estimate['total'], 1234);
  });

  test('getChatHistory unwraps the messages key', () async {
    final adapter = MockApiAdapter((options) {
      if (options.path == '/projects/p1/chat') {
        return const MockResponse(200, {
          'messages': [
            {'role': 'user', 'content': 'hello'},
            {'role': 'assistant', 'content': 'hi'},
          ],
          'total': 2,
        });
      }
      return const MockResponse(404, {'detail': 'not found'});
    });
    final api = ApiClient(dio: mockDio(adapter));

    final messages = await api.getChatHistory('p1');

    expect(messages, hasLength(2));
    expect(messages.first['content'], 'hello');
    expect(messages.last['role'], 'assistant');
  });
}
