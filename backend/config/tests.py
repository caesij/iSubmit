from unittest.mock import Mock, patch

from django.test import RequestFactory, SimpleTestCase

from config.health import health_check


class HealthCheckTests(SimpleTestCase):
    def setUp(self):
        self.request = RequestFactory().get("/health/")

    @patch("config.health.Redis.from_url")
    @patch("config.health.connection.cursor")
    def test_health_check_returns_ok_when_database_and_redis_are_available(
        self, cursor, redis_from_url
    ):
        cursor.return_value.__enter__.return_value = Mock()
        redis_from_url.return_value.ping.return_value = True

        response = health_check(self.request)

        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(response.content, {"status": "ok"})

    @patch("config.health.Redis.from_url")
    @patch("config.health.connection.cursor")
    def test_health_check_returns_unavailable_when_redis_is_down(
        self, cursor, redis_from_url
    ):
        cursor.return_value.__enter__.return_value = Mock()
        redis_from_url.return_value.ping.side_effect = OSError("Redis unavailable")

        response = health_check(self.request)

        self.assertEqual(response.status_code, 503)
        self.assertJSONEqual(response.content, {"status": "unavailable"})
