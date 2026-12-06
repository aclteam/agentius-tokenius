import io
import json
import unittest
from unittest.mock import Mock, patch
from urllib.error import URLError

from harness.failure import InvalidPlanError, InvalidPlanNotice, reject_invalid_plan
from harness.telegram import TelegramDeliveryError, TelegramNotifier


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

    def test_telegram_delivers_notice_through_failure_handler(self):
        notify = TelegramNotifier("test-token", "-123")
        with patch("harness.telegram.urlopen", return_value=io.BytesIO(b'{"ok": true}')) as send:
            with self.assertRaises(InvalidPlanError) as error:
                reject_invalid_plan(self.notice, notify=notify)
        send.assert_called_once()
        request = send.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.telegram.org/bottest-token/sendMessage")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(json.loads(request.data), {
            "chat_id": "-123",
            "text": "ATL rejected a plan for fixture\nSide: allies\nModel: vendor/model\n- Missing orders field",
        })
        self.assertIsNone(error.exception.__cause__)

    def test_telegram_rejects_unconfirmed_delivery(self):
        notify = TelegramNotifier("test-token", "-123")
        with patch("harness.telegram.urlopen", return_value=io.BytesIO(b'{"ok": false}')):
            with self.assertRaisesRegex(TelegramDeliveryError, "did not confirm"):
                notify(self.notice)

    def test_telegram_omits_token_from_transport_error(self):
        notify = TelegramNotifier("test-token", "-123")
        with patch("harness.telegram.urlopen", side_effect=URLError("failed posting /bottest-token")):
            with self.assertRaises(TelegramDeliveryError) as error:
                notify(self.notice)
        self.assertNotIn("test-token", str(error.exception))
        self.assertTrue(error.exception.__suppress_context__)

    def test_telegram_bounds_long_notices(self):
        notify = TelegramNotifier("test-token", "-123")
        notice = InvalidPlanNotice("fixture", "axis", "vendor/model", ("😀" * 4096,))
        with patch("harness.telegram.urlopen", return_value=io.BytesIO(b'{"ok": true}')) as send:
            notify(notice)
        message = json.loads(send.call_args.args[0].data)["text"]
        self.assertLessEqual(len(message.encode("utf-16-le")), 8192)
        self.assertTrue(message.endswith("…"))
