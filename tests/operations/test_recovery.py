import unittest
from unittest.mock import Mock
class OperationalError(Exception):
    pass
from app.workers.recovery import run_resilient


class RecoveryTests(unittest.TestCase):
    def test_reconnect(self):
        session = Mock(side_effect=[OperationalError(), 'ok'])
        sleep = Mock()
        self.assertEqual(run_resilient(session, OperationalError, sleep=sleep), 'ok')
        sleep.assert_called_once_with(1)

    def test_bounded_backoff(self):
        session = Mock(side_effect=[OperationalError()] * 5 + [None])
        sleep = Mock()
        run_resilient(session, OperationalError, sleep=sleep, max_delay=4)
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [1,2,4,4,4])

    def test_non_database_error_not_swallowed(self):
        with self.assertRaises(ValueError):
            run_resilient(Mock(side_effect=ValueError()), OperationalError, sleep=Mock())
