"""Host-based URL routing middleware.

Routes requests to different URLconfs based on the request host so the public
website and staff portal can live on separate domains/subdomains.
"""


class StaffDomainMiddleware:
    """Switch to the staff URLconf when the host matches a staff domain pattern."""

    STAFF_HOST_PREFIXES = ("staff", "portal", "internal")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = request.get_host().split(":")[0].lower()
        if host.split(".", 1)[0] in self.STAFF_HOST_PREFIXES:
            request.urlconf = "config.staff_urls"
        return self.get_response(request)
