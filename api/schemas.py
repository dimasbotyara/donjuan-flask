"""
Pydantic schemas for API request/response validation
"""
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator


class GenerateRequest(BaseModel):
    """Request schema for dungeon generation"""
    scene_type: Literal["Dungeon", "Forest", "Camp", "Village"] = "Dungeon"
    
    # Grid settings
    n_rows: int = Field(default=20, ge=5, le=100)
    n_cols: int = Field(default=20, ge=5, le=100)
    grid_type: Literal["Square", "Hex"] = "Square"
    
    # Dungeon-specific
    max_rooms: int = Field(default=10, ge=1, le=50)
    min_size: int = Field(default=2, ge=1, le=20)
    max_size: int = Field(default=4, ge=1, le=20)
    door_probability: float = Field(default=1.0, ge=0.0, le=1.0)
    
    # Rendering (Dungeon only)
    render_style: Literal["Simple", "Textured"] = "Textured"
    pack: str = "stone"
    wall_shadows: bool = True
    torchlight: bool = True
    moss_and_cracks: bool = True
    pillars: bool = True
    wall_lines: bool = True
    
    # Forest-specific
    tree_density: float = Field(default=0.08, ge=0.0, le=1.0)
    undergrowth_density: float = Field(default=0.12, ge=0.0, le=1.0)
    min_tree_spacing: int = Field(default=2, ge=1, le=6)
    
    # Camp-specific
    n_fires: int = Field(default=1, ge=1, le=4)
    n_tents: int = Field(default=6, ge=2, le=16)
    # Fraction of the grid half-size, matching ``CampRandomizer`` (and the
    # desktop GUI, which exposes it as a 20–70 % slider).
    camp_radius: float = Field(default=0.4, ge=0.2, le=0.7)
    perimeter_tree_density: float = Field(default=0.05, ge=0.0, le=0.25)
    
    # Village-specific
    n_buildings: int = Field(default=10, ge=2, le=30)
    min_building_size: int = Field(default=2, ge=1, le=8)
    max_building_size: int = Field(default=4, ge=1, le=10)
    road_branchiness: float = Field(default=0.2, ge=0.0, le=1.0)
    
    # Generation
    seed: Optional[int] = None

    @field_validator('pack')
    @classmethod
    def pack_must_exist(cls, v):
        # Single source of truth lives in the renderer; importing lazily keeps
        # matplotlib from being configured before the generator sets a backend.
        from donjuan.dungeon.renderer import PACK_NAMES

        if v not in PACK_NAMES:
            raise ValueError(
                f"Unknown texture pack {v!r}. Choose from: {', '.join(PACK_NAMES)}"
            )
        return v

    @field_validator('max_size')
    @classmethod
    def max_size_must_be_greater_than_min(cls, v, info):
        if 'min_size' in info.data and v < info.data['min_size']:
            raise ValueError('max_size must be >= min_size')
        return v
    
    @field_validator('max_building_size')
    @classmethod
    def max_building_size_check(cls, v, info):
        if 'min_building_size' in info.data and v < info.data['min_building_size']:
            raise ValueError('max_building_size must be >= min_building_size')
        return v


class GenerateResponse(BaseModel):
    """Response schema for generation"""
    success: bool
    session_id: str
    image_url: str
    seed: int
    stats: dict
    elapsed_ms: float
    error: Optional[str] = None


class ExportRequest(BaseModel):
    """Request schema for Foundry export"""
    session_id: str
    scene_name: str = "DonJuan Scene"


class ExportResponse(BaseModel):
    """Response schema for export"""
    success: bool
    download_url: Optional[str] = None
    error: Optional[str] = None


class EditWallRequest(BaseModel):
    """Request schema for wall editing"""
    session_id: str
    cell_y: int
    cell_x: int
    edge_index: int  # 0=top, 1=right, 2=bottom, 3=left
    action: Literal["toggle_door", "cycle_door", "toggle_wall", "set_wall_kind"]
    wall_kind: Optional[str] = None  # for set_wall_kind action


class EditCellRequest(BaseModel):
    """Request schema for cell editing"""
    session_id: str
    cell_y: int
    cell_x: int
    action: Literal["toggle_fill", "set_theme"]
    theme: Optional[str] = None  # for set_theme action


class EditActionRequest(BaseModel):
    session_id: str
    action: Literal["paint", "theme", "door"]
    cells: Optional[list[tuple[int, int]]] = None
    row: Optional[int] = Field(default=None, ge=0)
    col: Optional[int] = Field(default=None, ge=0)
    edge_index: Optional[int] = Field(default=None, ge=0, le=3)
    theme: str = "default"
    tool: Optional[str] = None


class UndoRequest(BaseModel):
    session_id: str
