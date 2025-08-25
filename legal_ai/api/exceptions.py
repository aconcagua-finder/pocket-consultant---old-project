from rest_framework.exceptions import APIException

class InvalidTokenException(APIException):
    status_code = 401
    default_detail = 'Invalid or expired token'
    default_code = 'invalid_token'