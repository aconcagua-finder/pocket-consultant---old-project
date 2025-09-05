from rest_framework.renderers import JSONRenderer

class ApiRenderer(JSONRenderer):
    def render(self, data, accepted_media_type=None, renderer_context=None):
        response = {
            'data': data.get('data') if isinstance(data, dict) else data,
            'error': data.get('error') if isinstance(data, dict) else None
        }
        return super().render(response, accepted_media_type, renderer_context)