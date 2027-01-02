from unittest.mock import patch
from app.services.regulatory.monitoring import check_source


def test_transient_response_retried():
    with patch('app.services.regulatory.monitoring._check_source', side_effect=[{'http_status': 202}, {'http_status': 200}]) as check, patch('time.sleep'):
        assert check_source('https://eur-lex.europa.eu/', 'old')['http_status'] == 200
        assert check.call_count == 2
        assert check.call_args.args == ('https://eur-lex.europa.eu/', 'old')
