"""Public list of affiliate partner links (see app/partners.py)."""

from fastapi import APIRouter, Response

from ..partners import TIPS, partner_links

router = APIRouter(tags=["partners"])


@router.get("/partners")
def list_partners(response: Response) -> dict:
    """Tips in display order and the partner link for each slot that has one."""
    response.headers["Cache-Control"] = "public, max-age=3600"
    links = partner_links()
    return {"tips": [{"key": key, **links.get(key, {})} for key in TIPS]}
