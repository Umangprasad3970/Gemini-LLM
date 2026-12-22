from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, HttpUrl, Field, ConfigDict

class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    base_url: str = Field(...)
    approved_domain_scope: str = Field(...)
    mode: str = Field("READ_ONLY", pattern="^(READ_ONLY|SAFE_SYNTHETIC|FULL_TEST)$")
    max_pages: int = Field(50, ge=1, le=500)
    max_depth: int = Field(4, ge=1, le=10)

class ScopeApprovalCreate(BaseModel):
    confirm_ownership: bool = Field(..., description="User explicit confirmation of permission to test")
    allow_subdomains: bool = Field(False)
    allowed_hosts: Optional[List[str]] = None

class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    owner_user_id: str
    name: str
    base_url: str
    approved_domain_scope: str
    mode: str
    max_pages: int
    max_depth: int
    created_at: datetime
    retention_days: int
