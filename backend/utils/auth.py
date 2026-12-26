"""
backend/utils/auth.py
A browser may only act on the account it is signed in to.
"""

from flask import session

from backend.utils.responses import error_response


def owner_error(user_id):
    """Returns an error response unless the signed-in user is `user_id`, else None."""
    signed_in = session.get("user_id")
    if not signed_in:
        return error_response("Please log in to do that.", code="UNAUTHORIZED", status_code=401)
    if signed_in != user_id:
        return error_response("You can only access your own account.", code="FORBIDDEN", status_code=403)
    return None
