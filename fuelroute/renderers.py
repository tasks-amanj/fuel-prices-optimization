from rest_framework.renderers import TemplateHTMLRenderer


class RouteMapRenderer(TemplateHTMLRenderer):
    """Renders a route plan on the map page. A request that fails gets the same page, showing its errors."""

    template_name = "fuelroute/map.html"
    exception_template_names = [template_name]

    def get_template_context(self, data, renderer_context):
        if renderer_context["response"].exception:
            return {"plan": None, "error": data}
        return {"plan": data, "error": None}
