from unittest.mock import patch

from django.urls import reverse

from temba.tests import TembaTest
from temba.tests.requests import MockResponse

from ...models import Channel
from .views import CONFIG_COUNTRY_SENDER_NUMBER, CONFIG_SENDER_NAME, TOKEN_URL


class OrangeTypeTest(TembaTest):
    def _valid_token_response(self):
        return MockResponse(200, '{"access_token": "token-123", "expires_in": "3600"}')

    @patch("requests.post")
    def test_claim(self, mock_post):
        mock_post.return_value = self._valid_token_response()

        Channel.objects.all().delete()

        self.login(self.admin)

        url = reverse("channels.types.orange.claim")

        response = self.client.get(reverse("channels.channel_claim"))
        self.assertContains(response, url)

        response = self.client.get(url)
        post_data = response.context["form"].initial

        post_data["country"] = "CI"
        post_data["number"] = "9991"
        post_data["client_id"] = "orange-client-id"
        post_data["client_secret"] = "orange-client-secret"
        post_data["sender_name"] = "MyService"

        response = self.client.post(url, post_data)

        channel = Channel.objects.get()

        self.assertEqual("CI", channel.country)
        self.assertTrue(channel.uuid)
        self.assertEqual("9991", channel.address)
        self.assertEqual("+2250000", channel.config[CONFIG_COUNTRY_SENDER_NUMBER])
        self.assertEqual("orange-client-id", channel.config[Channel.CONFIG_API_KEY])
        self.assertEqual("orange-client-secret", channel.config[Channel.CONFIG_AUTH_TOKEN])
        self.assertEqual("MyService", channel.config[CONFIG_SENDER_NAME])
        self.assertEqual("OR", channel.channel_type)

        mock_post.assert_called_once_with(
            TOKEN_URL,
            data={"grant_type": "client_credentials"},
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
            },
            auth=("orange-client-id", "orange-client-secret"),
            timeout=30,
        )

        config_url = reverse("channels.channel_configuration", args=[channel.uuid])
        self.assertRedirect(response, config_url)

        response = self.client.get(config_url)
        self.assertEqual(200, response.status_code)

        self.assertContains(response, reverse("courier.or", args=[channel.uuid, "status"]))
        self.assertContains(response, reverse("courier.or", args=[channel.uuid, "receive"]))

    @patch("requests.post")
    def test_claim_without_sender_name(self, mock_post):
        mock_post.return_value = self._valid_token_response()

        Channel.objects.all().delete()

        self.login(self.admin)
        url = reverse("channels.types.orange.claim")

        response = self.client.get(url)
        post_data = response.context["form"].initial
        post_data["country"] = "SN"
        post_data["number"] = "12345"
        post_data["client_id"] = "client-id"
        post_data["client_secret"] = "client-secret"
        post_data["sender_name"] = ""

        self.client.post(url, post_data)

        channel = Channel.objects.get()
        self.assertEqual("12345", channel.address)
        self.assertEqual("+2210000", channel.config[CONFIG_COUNTRY_SENDER_NUMBER])
        self.assertNotIn(CONFIG_SENDER_NAME, channel.config)

    def test_claim_invalid_sender_name(self):
        Channel.objects.all().delete()

        self.login(self.admin)
        url = reverse("channels.types.orange.claim")

        response = self.client.get(url)
        post_data = response.context["form"].initial
        post_data["country"] = "CI"
        post_data["number"] = "9991"
        post_data["client_id"] = "client-id"
        post_data["client_secret"] = "client-secret"
        post_data["sender_name"] = "Bad@Name!"

        response = self.client.post(url, post_data)
        self.assertFormError(
            response, "form", "sender_name", "Sender name may only contain letters, numbers, and spaces."
        )

    @patch("requests.post")
    def test_claim_invalid_credentials(self, mock_post):
        mock_post.return_value = MockResponse(401, '{"error": "invalid_client"}')

        Channel.objects.all().delete()

        self.login(self.admin)
        url = reverse("channels.types.orange.claim")

        response = self.client.get(url)
        post_data = response.context["form"].initial
        post_data["country"] = "CI"
        post_data["number"] = "9991"
        post_data["client_id"] = "bad-id"
        post_data["client_secret"] = "bad-secret"
        post_data["sender_name"] = ""

        response = self.client.post(url, post_data)
        self.assertFormError(
            response,
            "form",
            None,
            "Your Orange Client ID and Client Secret seem invalid. Please check them again and retry.",
        )
        self.assertFalse(Channel.objects.exists())
