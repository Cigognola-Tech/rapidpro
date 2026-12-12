import re

import requests
from smartmin.views import SmartFormView

from django import forms
from django.utils.translation import gettext_lazy as _

from temba.utils.fields import SelectWidget

from ...models import Channel
from ...views import ClaimViewMixin

CONFIG_SENDER_NAME = "sender_name"
CONFIG_COUNTRY_SENDER_NUMBER = "country_sender_number"

TOKEN_URL = "https://api.orange.com/oauth/v3/token"

COUNTRY_SENDER_NUMBERS = {
    "BW": "+2670000",
    "BF": "+2260000",
    "CM": "+2370000",
    "CI": "+2250000",
    "GN": "+2240000",
    "GW": "+2450000",
    "CD": "+2430000",
    "JO": "+9620000",
    "LR": "+2310000",
    "ML": "+2230000",
    "MG": "+2610000",
    "SN": "+2210000",
    "TN": "+2160000",
}

COUNTRY_CHOICES = (
    ("BW", _("Botswana")),
    ("BF", _("Burkina Faso")),
    ("CM", _("Cameroon")),
    ("CI", _("Côte d'Ivoire")),
    ("GN", _("Guinea")),
    ("GW", _("Guinea-Bissau")),
    ("CD", _("DR Congo")),
    ("JO", _("Jordan")),
    ("LR", _("Liberia")),
    ("ML", _("Mali")),
    ("MG", _("Madagascar")),
    ("SN", _("Senegal")),
    ("TN", _("Tunisia")),
)


class ClaimView(ClaimViewMixin, SmartFormView):
    class Form(ClaimViewMixin.Form):
        country = forms.ChoiceField(
            choices=COUNTRY_CHOICES,
            widget=SelectWidget(attrs={"searchable": True}),
            label=_("Country"),
            help_text=_("The country this Orange SMS API subscription is for"),
        )
        number = forms.CharField(
            max_length=16,
            min_length=1,
            label=_("Short Code / Sender"),
            help_text=_(
                "Your authorized short code or sender from the Orange Developer console "
                "(e.g. 9991 for SMS OCI Default)"
            ),
        )
        client_id = forms.CharField(
            label=_("Client ID"),
            help_text=_("The Client ID from your Orange Developer application"),
        )
        client_secret = forms.CharField(
            label=_("Client Secret"),
            help_text=_("The Client Secret from your Orange Developer application"),
        )
        sender_name = forms.CharField(
            required=False,
            max_length=11,
            label=_("Sender Name"),
            help_text=_(
                "Optional custom alphanumeric sender name (max 11 characters). "
                "Must be whitelisted by Orange. Leave blank to use the default authorized sender."
            ),
        )

        def clean_number(self):
            return self.cleaned_data["number"].strip()

        def clean_sender_name(self):
            sender_name = self.cleaned_data.get("sender_name", "").strip()
            if sender_name and not re.match(r"^[A-Za-z0-9 ]+$", sender_name):
                raise forms.ValidationError(_("Sender name may only contain letters, numbers, and spaces."))
            return sender_name

        def clean(self):
            cleaned_data = super().clean()
            client_id = cleaned_data.get("client_id")
            client_secret = cleaned_data.get("client_secret")

            if not client_id or not client_secret:
                return cleaned_data

            try:
                response = requests.post(
                    TOKEN_URL,
                    data={"grant_type": "client_credentials"},
                    headers={
                        "Content-Type": "application/x-www-form-urlencoded",
                        "Accept": "application/json",
                    },
                    auth=(client_id, client_secret),
                    timeout=30,
                )
            except requests.RequestException:
                raise forms.ValidationError(
                    _("Unable to connect to Orange to verify your credentials. Please try again.")
                )

            try:
                access_token = response.json().get("access_token") if response.status_code // 100 == 2 else None
            except ValueError:
                access_token = None

            if not access_token:
                raise forms.ValidationError(
                    _("Your Orange Client ID and Client Secret seem invalid. Please check them again and retry.")
                )

            return cleaned_data

    form_class = Form

    def form_valid(self, form):
        data = form.cleaned_data
        country = data["country"]
        address = data["number"]

        config = {
            Channel.CONFIG_API_KEY: data["client_id"],
            Channel.CONFIG_AUTH_TOKEN: data["client_secret"],
            CONFIG_COUNTRY_SENDER_NUMBER: COUNTRY_SENDER_NUMBERS[country],
        }
        if data.get("sender_name"):
            config[CONFIG_SENDER_NAME] = data["sender_name"]

        self.object = Channel.create(
            self.request.org,
            self.request.user,
            country,
            self.channel_type,
            name=f"Orange: {address}",
            address=address,
            config=config,
        )

        return super().form_valid(form)
