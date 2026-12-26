"""
ml package initialization.
Exposes the primary recommendation and alternative tool APIs for Member 3 (Flask Backend) and evaluation.
"""

def recommend_tools(task_description: str, filters: dict = None, top_k: int = 3, **kwargs):
    from ml.recommender import recommend_tools as _rec
    return _rec(task_description, filters=filters, top_k=top_k, **kwargs)

def recommend_products(user_id=None, task_description: str = "", top_n: int = 5, **kwargs):
    from ml.recommender import recommend_products as _rec_p
    return _rec_p(user_id=user_id, task_description=task_description, top_n=top_n, **kwargs)

def get_similar_tools(tool_id: int, limit: int = 3):
    from ml.recommender import get_similar_tools as _sim
    return _sim(tool_id=tool_id, limit=limit)

__all__ = ["recommend_tools", "recommend_products", "get_similar_tools"]
