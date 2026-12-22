from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, ConfigDict

class DiscoveredElementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    page_id: str
    stable_element_key: str
    tag_name: str
    role: Optional[str]
    accessible_name: Optional[str]
    locator_candidates: List[Dict[str, Any]]
    bounds: Optional[Dict[str, Any]]
    is_interactive: bool
    risk_level: str

class DiscoveredPageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    canonical_url: str
    page_type: str
    status_code: Optional[int]
    template_fingerprint: Optional[str]
    render_status: str
    discovered_at: datetime
    element_count: Optional[int] = 0

class DiscoveryTriggerResponse(BaseModel):
    project_id: str
    status: str
    message: str
