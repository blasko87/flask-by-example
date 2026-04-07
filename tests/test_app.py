import json
import pytest
from unittest.mock import MagicMock, patch, call
from collections import Counter


# ---------------------------------------------------------------------------
# count_and_save_words – happy path
# ---------------------------------------------------------------------------

class TestCountAndSaveWordsHappyPath:
    """Happy-path tests for the core word-counting function."""

    @patch('app.db')
    @patch('app.Result')
    @patch('app.requests.get')
    def test_returns_result_id_on_success(self, mock_get, MockResult, mock_db):
        """A valid URL should be fetched, processed, saved, and return the DB id."""
        from app import count_and_save_words

        mock_get.return_value.text = (
            '<html><body><p>hello world hello python python python</p></body></html>'
        )
        mock_result = MagicMock()
        mock_result.id = 42
        MockResult.return_value = mock_result

        result = count_and_save_words('http://example.com')

        assert result == 42
        mock_get.assert_called_once_with('http://example.com')
        mock_db.session.add.assert_called_once_with(mock_result)
        mock_db.session.commit.assert_called_once()

    @patch('app.db')
    @patch('app.Result')
    @patch('app.requests.get')
    def test_counts_words_correctly(self, mock_get, MockResult, mock_db):
        """Word counts passed to Result should reflect actual frequencies."""
        from app import count_and_save_words

        mock_get.return_value.text = '<p>apple banana apple cherry apple banana</p>'
        mock_result = MagicMock()
        mock_result.id = 1
        MockResult.return_value = mock_result

        count_and_save_words('http://example.com')

        # Inspect the keyword args passed to Result(...)
        _, kwargs = MockResult.call_args
        raw_counts = kwargs['result_all']
        assert raw_counts['apple'] == 3
        assert raw_counts['banana'] == 2
        assert raw_counts['cherry'] == 1

    @patch('app.db')
    @patch('app.Result')
    @patch('app.requests.get')
    def test_filters_stop_words(self, mock_get, MockResult, mock_db):
        """Common English stop words should be removed from result_no_stop_words."""
        from app import count_and_save_words

        # "the", "is", "a" are stop words; "python" is not
        mock_get.return_value.text = '<p>the python is a python</p>'
        mock_result = MagicMock()
        mock_result.id = 1
        MockResult.return_value = mock_result

        count_and_save_words('http://example.com')

        _, kwargs = MockResult.call_args
        no_stop = kwargs['result_no_stop_words']
        assert 'python' in no_stop
        assert no_stop['python'] == 2
        # Stop words must not appear
        for sw in ('the', 'is', 'a'):
            assert sw not in no_stop

    @patch('app.db')
    @patch('app.Result')
    @patch('app.requests.get')
    def test_strips_html_tags(self, mock_get, MockResult, mock_db):
        """HTML tags and attributes must not appear in the word counts."""
        from app import count_and_save_words

        mock_get.return_value.text = (
            '<html><head><title>Page</title></head>'
            '<body><div class="main"><p>flask web</p></div></body></html>'
        )
        mock_result = MagicMock()
        mock_result.id = 1
        MockResult.return_value = mock_result

        count_and_save_words('http://example.com')

        _, kwargs = MockResult.call_args
        raw_counts = kwargs['result_all']
        # HTML tag names / attribute values should not be counted
        assert 'div' not in raw_counts
        assert 'class' not in raw_counts
        assert 'main' not in raw_counts
        # Actual text content should be counted
        assert 'web' in raw_counts

    @patch('app.db')
    @patch('app.Result')
    @patch('app.requests.get')
    def test_saves_url_to_result(self, mock_get, MockResult, mock_db):
        """The original URL should be stored in the Result object."""
        from app import count_and_save_words

        mock_get.return_value.text = '<p>word</p>'
        mock_result = MagicMock()
        mock_result.id = 1
        MockResult.return_value = mock_result

        count_and_save_words('http://example.com/page')

        _, kwargs = MockResult.call_args
        assert kwargs['url'] == 'http://example.com/page'


# ---------------------------------------------------------------------------
# count_and_save_words – edge cases
# ---------------------------------------------------------------------------

class TestCountAndSaveWordsEdgeCases:
    """Edge-case tests for count_and_save_words."""

    @patch('app.db')
    @patch('app.Result')
    @patch('app.requests.get')
    def test_empty_html_body(self, mock_get, MockResult, mock_db):
        """An empty HTML page should produce empty word counts."""
        from app import count_and_save_words

        mock_get.return_value.text = '<html><body></body></html>'
        mock_result = MagicMock()
        mock_result.id = 1
        MockResult.return_value = mock_result

        result = count_and_save_words('http://example.com')

        assert result == 1
        _, kwargs = MockResult.call_args
        assert dict(kwargs['result_all']) == {}
        assert dict(kwargs['result_no_stop_words']) == {}

    @patch('app.db')
    @patch('app.Result')
    @patch('app.requests.get')
    def test_punctuation_only_content(self, mock_get, MockResult, mock_db):
        """Content with only punctuation should produce empty word counts."""
        from app import count_and_save_words

        mock_get.return_value.text = '<p>... !!! ??? --- ###</p>'
        mock_result = MagicMock()
        mock_result.id = 1
        MockResult.return_value = mock_result

        count_and_save_words('http://example.com')

        _, kwargs = MockResult.call_args
        assert dict(kwargs['result_all']) == {}
        assert dict(kwargs['result_no_stop_words']) == {}

    @patch('app.db')
    @patch('app.Result')
    @patch('app.requests.get')
    def test_only_stop_words(self, mock_get, MockResult, mock_db):
        """Content containing only stop words should have empty no_stop_words count."""
        from app import count_and_save_words

        mock_get.return_value.text = '<p>the is a an and but or</p>'
        mock_result = MagicMock()
        mock_result.id = 1
        MockResult.return_value = mock_result

        count_and_save_words('http://example.com')

        _, kwargs = MockResult.call_args
        # raw count should have words
        assert len(kwargs['result_all']) > 0
        # but no_stop_words should be empty
        assert dict(kwargs['result_no_stop_words']) == {}

    @patch('app.db')
    @patch('app.Result')
    @patch('app.requests.get')
    def test_mixed_case_stop_words(self, mock_get, MockResult, mock_db):
        """Stop-word filtering should be case-insensitive."""
        from app import count_and_save_words

        mock_get.return_value.text = '<p>The THE the Python PYTHON</p>'
        mock_result = MagicMock()
        mock_result.id = 1
        MockResult.return_value = mock_result

        count_and_save_words('http://example.com')

        _, kwargs = MockResult.call_args
        no_stop = kwargs['result_no_stop_words']
        # "the" in any case should be filtered; "Python"/"PYTHON" should remain
        for key in no_stop:
            assert key.lower() != 'the'
        # Both case variants of "python" should be in raw counts
        assert 'Python' in no_stop or 'PYTHON' in no_stop

    @patch('app.db')
    @patch('app.Result')
    @patch('app.requests.get')
    def test_large_html_document(self, mock_get, MockResult, mock_db):
        """Function should handle a large HTML document without errors."""
        from app import count_and_save_words

        words = ' '.join(['word'] * 10000)
        mock_get.return_value.text = f'<p>{words}</p>'
        mock_result = MagicMock()
        mock_result.id = 1
        MockResult.return_value = mock_result

        count_and_save_words('http://example.com')

        _, kwargs = MockResult.call_args
        assert kwargs['result_all']['word'] == 10000

    @patch('app.db')
    @patch('app.Result')
    @patch('app.requests.get')
    def test_special_characters_in_text(self, mock_get, MockResult, mock_db):
        """Words with special characters mixed in should be handled gracefully."""
        from app import count_and_save_words

        mock_get.return_value.text = '<p>hello-world foo_bar baz123</p>'
        mock_result = MagicMock()
        mock_result.id = 1
        MockResult.return_value = mock_result

        count_and_save_words('http://example.com')

        _, kwargs = MockResult.call_args
        raw_counts = kwargs['result_all']
        # These tokens contain at least one letter, so they should be counted
        assert 'hello-world' in raw_counts or 'hello' in raw_counts
        assert 'baz123' in raw_counts or 'baz' in raw_counts

    @patch('app.db')
    @patch('app.Result')
    @patch('app.requests.get')
    def test_unicode_content(self, mock_get, MockResult, mock_db):
        """Unicode text content should not cause errors."""
        from app import count_and_save_words

        mock_get.return_value.text = '<p>café résumé naïve</p>'
        mock_result = MagicMock()
        mock_result.id = 1
        MockResult.return_value = mock_result

        result = count_and_save_words('http://example.com')

        # Should complete without error
        assert result == 1


# ---------------------------------------------------------------------------
# count_and_save_words – error conditions
# ---------------------------------------------------------------------------

class TestCountAndSaveWordsErrors:
    """Error-handling tests for count_and_save_words."""

    @patch('app.requests.get', side_effect=Exception('Connection refused'))
    def test_network_error_returns_error_dict(self, mock_get):
        """A network error should return an error dict, not raise."""
        from app import count_and_save_words

        result = count_and_save_words('http://unreachable.example.com')

        assert isinstance(result, dict)
        assert 'error' in result
        assert len(result['error']) == 1
        assert "Unable to get URL" in result['error'][0]

    @patch('app.requests.get', side_effect=ConnectionError('DNS failure'))
    def test_connection_error_returns_error_dict(self, mock_get):
        """ConnectionError should be caught and returned as error dict."""
        from app import count_and_save_words

        result = count_and_save_words('http://bad-dns.example.com')

        assert isinstance(result, dict)
        assert 'error' in result
        assert "Unable to get URL" in result['error'][0]

    @patch('app.requests.get', side_effect=TimeoutError('Request timed out'))
    def test_timeout_error_returns_error_dict(self, mock_get):
        """TimeoutError should be caught and returned as error dict."""
        from app import count_and_save_words

        result = count_and_save_words('http://slow.example.com')

        assert isinstance(result, dict)
        assert 'error' in result

    @patch('app.db')
    @patch('app.Result', side_effect=Exception('DB insert failed'))
    @patch('app.requests.get')
    def test_database_save_failure(self, mock_get, MockResult, mock_db):
        """A database error during save should return an error dict."""
        from app import count_and_save_words

        mock_get.return_value.text = '<p>hello world</p>'

        result = count_and_save_words('http://example.com')

        assert isinstance(result, dict)
        assert 'error' in result
        assert "Unable to add item to database" in result['error'][0]

    @patch('app.db')
    @patch('app.requests.get')
    def test_db_commit_failure(self, mock_get, mock_db):
        """If db.session.commit() raises, an error dict should be returned."""
        from app import count_and_save_words

        mock_get.return_value.text = '<p>hello world</p>'
        mock_db.session.commit.side_effect = Exception('commit failed')

        with patch('app.Result') as MockResult:
            mock_result = MagicMock()
            MockResult.return_value = mock_result
            result = count_and_save_words('http://example.com')

        assert isinstance(result, dict)
        assert 'error' in result
        assert "Unable to add item to database" in result['error'][0]


# ---------------------------------------------------------------------------
# Route: GET /
# ---------------------------------------------------------------------------

class TestIndexRoute:
    """Tests for the index route."""

    def test_get_index_returns_200(self, client):
        """GET / should return 200 and render the template."""
        response = client.get('/')
        assert response.status_code == 200

    def test_get_index_contains_html(self, client):
        """GET / should return HTML content with the app title."""
        response = client.get('/')
        assert b'Wordcount' in response.data

    def test_post_index_returns_200(self, client):
        """POST / is allowed by the route definition and should return 200."""
        response = client.post('/')
        assert response.status_code == 200


# ---------------------------------------------------------------------------
# Route: POST /start
# ---------------------------------------------------------------------------

class TestStartRoute:
    """Tests for the /start endpoint that enqueues word-count jobs."""

    @patch('app.q')
    def test_post_start_with_http_url(self, mock_queue, client):
        """POST /start with an http:// URL should enqueue the job as-is."""
        mock_job = MagicMock()
        mock_job.get_id.return_value = 'job-123'
        mock_queue.enqueue_call.return_value = mock_job

        response = client.post(
            '/start',
            data=json.dumps({'url': 'http://example.com'}),
            content_type='application/json',
        )

        assert response.status_code == 200
        assert response.data == b'job-123'
        # The URL should be passed unchanged
        _, kwargs = mock_queue.enqueue_call.call_args
        assert kwargs['args'] == ('http://example.com',)

    @patch('app.q')
    def test_post_start_with_https_url(self, mock_queue, client):
        """POST /start with an https:// URL should keep the protocol."""
        mock_job = MagicMock()
        mock_job.get_id.return_value = 'job-456'
        mock_queue.enqueue_call.return_value = mock_job

        response = client.post(
            '/start',
            data=json.dumps({'url': 'https://secure.example.com'}),
            content_type='application/json',
        )

        assert response.status_code == 200
        _, kwargs = mock_queue.enqueue_call.call_args
        assert kwargs['args'] == ('https://secure.example.com',)

    @patch('app.q')
    def test_post_start_prepends_http_when_missing(self, mock_queue, client):
        """POST /start without a protocol should prepend http://."""
        mock_job = MagicMock()
        mock_job.get_id.return_value = 'job-789'
        mock_queue.enqueue_call.return_value = mock_job

        response = client.post(
            '/start',
            data=json.dumps({'url': 'example.com'}),
            content_type='application/json',
        )

        assert response.status_code == 200
        _, kwargs = mock_queue.enqueue_call.call_args
        assert kwargs['args'] == ('http://example.com',)

    @patch('app.q')
    def test_post_start_returns_job_id(self, mock_queue, client):
        """The response body should be the job ID string."""
        mock_job = MagicMock()
        mock_job.get_id.return_value = 'abc-def-ghi'
        mock_queue.enqueue_call.return_value = mock_job

        response = client.post(
            '/start',
            data=json.dumps({'url': 'http://example.com'}),
            content_type='application/json',
        )

        assert response.data.decode() == 'abc-def-ghi'

    @patch('app.q')
    def test_post_start_sets_result_ttl(self, mock_queue, client):
        """The enqueued job should have result_ttl=5000."""
        mock_job = MagicMock()
        mock_job.get_id.return_value = 'job-ttl'
        mock_queue.enqueue_call.return_value = mock_job

        client.post(
            '/start',
            data=json.dumps({'url': 'http://example.com'}),
            content_type='application/json',
        )

        _, kwargs = mock_queue.enqueue_call.call_args
        assert kwargs['result_ttl'] == 5000

    @patch('app.q')
    def test_post_start_with_www_url_prepends_http(self, mock_queue, client):
        """A www. URL without protocol should get http:// prepended."""
        mock_job = MagicMock()
        mock_job.get_id.return_value = 'job-www'
        mock_queue.enqueue_call.return_value = mock_job

        client.post(
            '/start',
            data=json.dumps({'url': 'www.example.com'}),
            content_type='application/json',
        )

        _, kwargs = mock_queue.enqueue_call.call_args
        assert kwargs['args'] == ('http://www.example.com',)


# ---------------------------------------------------------------------------
# Route: GET /results/<job_key>
# ---------------------------------------------------------------------------

class TestResultsRoute:
    """Tests for the /results/<job_key> endpoint."""

    @patch('app.Result')
    @patch('app.Job.fetch')
    def test_finished_job_returns_json_results(self, mock_fetch, MockResult, client):
        """A finished job should return the top-10 word counts as JSON."""
        mock_job = MagicMock()
        mock_job.is_finished = True
        mock_job.result = 1
        mock_fetch.return_value = mock_job

        mock_result_obj = MagicMock()
        mock_result_obj.result_no_stop_words = {
            'python': 50, 'flask': 30, 'web': 20, 'api': 15, 'data': 12,
            'code': 10, 'app': 8, 'test': 7, 'dev': 5, 'run': 4,
            'extra': 3, 'more': 2,
        }
        MockResult.query.filter_by.return_value.first.return_value = mock_result_obj

        response = client.get('/results/job-123')

        assert response.status_code == 200
        data = json.loads(response.data)
        # Should return exactly 10 results
        assert len(data) == 10
        # Should be sorted descending by count
        counts = [item[1] for item in data]
        assert counts == sorted(counts, reverse=True)
        # Top result should be 'python' with 50
        assert data[0][0] == 'python'
        assert data[0][1] == 50

    @patch('app.Job.fetch')
    def test_unfinished_job_returns_202(self, mock_fetch, client):
        """An unfinished job should return 202 with 'Nay!' body."""
        mock_job = MagicMock()
        mock_job.is_finished = False
        mock_fetch.return_value = mock_job

        response = client.get('/results/job-pending')

        assert response.status_code == 202
        assert response.data == b'Nay!'

    @patch('app.Result')
    @patch('app.Job.fetch')
    def test_finished_job_with_few_results(self, mock_fetch, MockResult, client):
        """A job with fewer than 10 words should return all of them."""
        mock_job = MagicMock()
        mock_job.is_finished = True
        mock_job.result = 2
        mock_fetch.return_value = mock_job

        mock_result_obj = MagicMock()
        mock_result_obj.result_no_stop_words = {'python': 5, 'flask': 3}
        MockResult.query.filter_by.return_value.first.return_value = mock_result_obj

        response = client.get('/results/job-456')

        assert response.status_code == 200
        data = json.loads(response.data)
        assert len(data) == 2

    @patch('app.Result')
    @patch('app.Job.fetch')
    def test_finished_job_filters_by_correct_id(self, mock_fetch, MockResult, client):
        """The result should be fetched using the job's result ID."""
        mock_job = MagicMock()
        mock_job.is_finished = True
        mock_job.result = 99
        mock_fetch.return_value = mock_job

        mock_result_obj = MagicMock()
        mock_result_obj.result_no_stop_words = {'word': 1}
        MockResult.query.filter_by.return_value.first.return_value = mock_result_obj

        client.get('/results/job-99')

        MockResult.query.filter_by.assert_called_once_with(id=99)

    @patch('app.Result')
    @patch('app.Job.fetch')
    def test_results_are_sorted_descending(self, mock_fetch, MockResult, client):
        """Results should be returned sorted by count in descending order."""
        mock_job = MagicMock()
        mock_job.is_finished = True
        mock_job.result = 3
        mock_fetch.return_value = mock_job

        mock_result_obj = MagicMock()
        mock_result_obj.result_no_stop_words = {
            'low': 1, 'medium': 5, 'high': 10,
        }
        MockResult.query.filter_by.return_value.first.return_value = mock_result_obj

        response = client.get('/results/job-sorted')

        data = json.loads(response.data)
        assert data[0] == ['high', 10]
        assert data[1] == ['medium', 5]
        assert data[2] == ['low', 1]

    @patch('app.Result')
    @patch('app.Job.fetch')
    def test_finished_job_with_empty_results(self, mock_fetch, MockResult, client):
        """A finished job with no words should return an empty JSON list."""
        mock_job = MagicMock()
        mock_job.is_finished = True
        mock_job.result = 4
        mock_fetch.return_value = mock_job

        mock_result_obj = MagicMock()
        mock_result_obj.result_no_stop_words = {}
        MockResult.query.filter_by.return_value.first.return_value = mock_result_obj

        response = client.get('/results/job-empty')

        assert response.status_code == 200
        data = json.loads(response.data)
        assert data == []
