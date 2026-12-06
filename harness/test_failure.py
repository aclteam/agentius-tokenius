import unittest
from unittest.mock import Mock

from harness.failure import InvalidPlanError, InvalidPlanNotice, reject_invalid_plan


class InvalidPlanTests(unittest.TestCase):
    def setUp(self):
        self.notice = InvalidPlanNotice(
            scenario_id="fixture",
            side="allies",
            model_id="vendor/model",
            validation_errors=("Missing orders field",),
        )

    def test_notifies_once_and_aborts_the_attempt(self):
        notify = Mock()
        with self.assertRaises(InvalidPlanError) as error:
            reject_invalid_plan(self.notice, notify=notify)
        notify.assert_called_once_with(self.notice)
        self.assertEqual(error.exception.notice, self.notice)

    def test_preserves_notification_error_and_still_aborts(self):
        unavailable = OSError("Notifier unavailable")
        notify = Mock(side_effect=unavailable)
        with self.assertRaises(InvalidPlanError) as error:
            reject_invalid_plan(self.notice, notify=notify)
        notify.assert_called_once_with(self.notice)
        self.assertEqual(error.exception.notice, self.notice)
        self.assertIs(error.exception.__cause__, unavailable)
