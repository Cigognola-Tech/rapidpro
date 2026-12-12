from django.utils.translation import gettext_lazy as _

from temba.channels.types.orange.views import ClaimView
from temba.contacts.models import URN

from ...models import ChannelType, ConfigUI


class OrangeType(ChannelType):
    """
    An Orange SMS Africa and Middle East channel (https://developer.orange.com/apis/sms/)
    """

    code = "OR"
    name = "Orange"
    category = ChannelType.Category.PHONE

    courier_url = r"^or/(?P<uuid>[a-z0-9\-]+)/(?P<action>status|receive)$"
    schemes = [URN.TEL_SCHEME]

    claim_blurb = _(
        "If you have an %(link)s number, you can connect it to communicate with your contacts."
    ) % {"link": '<a target="_blank" href="https://developer.orange.com/apis/sms/">Orange</a>'}
    claim_view = ClaimView

    config_ui = ConfigUI(
        blurb=_(
            "To finish configuring this channel, whitelist the following callback URLs in your Orange Developer "
            "application (Configure Callback). Callbacks must be HTTPS on port 443."
        ),
        endpoints=[
            ConfigUI.Endpoint(
                courier="receive",
                label=_("Receive URL"),
                help=_("This URL should be called by Orange when new messages are received on your short code."),
            ),
            ConfigUI.Endpoint(
                courier="status",
                label=_("Delivery Receipt URL"),
                help=_("This URL should be called by Orange when a message delivery status changes."),
            ),
        ],
    )
