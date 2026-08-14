from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional, Tuple

from bezier_curve import BezierCurveGenerator
from curve_models import Envelope2FenceInfo, RailPixelInfo
from envelope_types import EnvelopeInfo, Shape
import constants as c
from rail_orientation import RailDirection

from nbt import nbt

from container.Region import Region
from container.NBTTagBuilders import BlockStateBuilder, MetadataBuilder

Pixel = Tuple[int, int]
MatrixInfo = EnvelopeInfo | Envelope2FenceInfo | RailPixelInfo

class TunnelTemplateType(Enum):
    ELEVATED = "elevated"
    GROUND = "ground"
    UNDERGROUND = "underground"
    UNDERSEA = "undersea"

chosen_template = TunnelTemplateType.UNDERSEA  # Default template type; can be changed as needed

_layer_indices = {
    TunnelTemplateType.ELEVATED: [0, 1, 4],  # Ground layer, Rail layer, Overhead layer
    TunnelTemplateType.GROUND: [0, 1],        # Ground layer, Rail
    TunnelTemplateType.UNDERGROUND: [0, 1],   # Ground layer, Rail
    TunnelTemplateType.UNDERSEA: [i for i in range(6)],
}

@dataclass(frozen=True)
class MatrixCell:
    """Preprocessed matrix cell with a stable identity and optional metadata."""

    id: int
    info: Optional[MatrixInfo] = None

    # def __hash__(self) -> int:
    #     return hash((self.id, _info_signature(self.info)))


@dataclass(frozen=True)
class StateCell:
    """Value object with an integer id and dictionary state."""

    block_id: str
    state: Dict[str, object]

    def __hash__(self) -> int:
        return hash((self.block_id, _freeze_state(self.state)))
    
    def to_nbt(self) -> nbt.TAG_Compound:
        """Convert this StateCell to an NBT compound tag for Minecraft schematics."""
        builder = BlockStateBuilder(self.block_id)
        for key, value in self.state.items():
            builder.add_property(nbt.TAG_String(name=key, value=value))
        return builder.get_nbt_tag()

def _bool_to_str(value: bool) -> str:
    return "true" if value else "false"

def matrixcell_to_statecell_elevated(cell: MatrixCell, layer: int) -> StateCell | None:
    if layer == 0:
        # 地基层：铁轨->平滑玄武岩，一阶包络线->石砖楼梯，二阶包络线->石砖
        # 998 -> 石砖，999 -> 深板岩砖台阶
        if cell.id == c.POWERED_RAIL_VALUE or cell.id == 1:
            return StateCell(block_id="minecraft:smooth_basalt", state={})
        if cell.id > 900:
            if cell.id == c.ENVELOPE_CONFLICT_VALUE:
                # 999 -> 深板岩砖台阶
                return StateCell(block_id="minecraft:deepslate_brick_slab", state={"type": "bottom", "waterlogged": "false"})
            if cell.id == c.POWERED_RAIL_ENVELOPE_VALUE:
                # 998 -> 石砖
                return StateCell(block_id="minecraft:stone_bricks", state={})
        else:
            if cell.id >= 2:
                if cell.id % 4 in (2, 3):
                    # 一阶包络线->石砖楼梯
                    assert isinstance(cell.info, EnvelopeInfo), f"Expected EnvelopeInfo for envelope cell, got {type(cell.info)}"
                    facing = cell.info.facing.name.lower()
                    shape = cell.info.shape.name.lower()
                                        
                    return StateCell(block_id="minecraft:stone_brick_stairs", 
                                     state={
                                        "facing": facing, 
                                        "half": "bottom", 
                                        "shape": shape, 
                                        "waterlogged": "false"
                                     })
                else:
                    # 二阶包络线->石砖
                    return StateCell(block_id="minecraft:stone_bricks", state={})
    elif layer == 1:
        # 铁轨层：-1->动力铁轨，1->普通铁轨，二阶包络线->白桦木栅栏
        if cell.id == c.POWERED_RAIL_VALUE or cell.id == 1:
            assert isinstance(cell.info, RailPixelInfo), f"Expected RailPixelInfo for rail cell, got {type(cell.info)}"
            if cell.id == c.POWERED_RAIL_VALUE:
                assert cell.info.direction in (RailDirection.SOUTH_NORTH, RailDirection.EAST_WEST), f"Powered rail should only be straight, got direction {cell.info.direction}"
                return StateCell(block_id="minecraft:powered_rail", 
                                 state={
                                     "shape": cell.info.direction.name.lower(),
                                     "powered": "false",
                                     "waterlogged": "false"
                                })
            else:
                return StateCell(block_id="minecraft:rail", 
                                 state={
                                     "shape": cell.info.direction.name.lower(),
                                     "waterlogged": "false"
                                })
        elif 900 >= cell.id >= 2 and cell.id % 4 in (0, 1):
            # 二阶包络线->白桦木栅栏
            assert isinstance(cell.info, Envelope2FenceInfo), f"Expected Envelope2FenceInfo for envelope2 cell, got {type(cell.info)}"
            state_dict: Dict[str, object] = {"waterlogged": "false"}
            
            key_list = ["east", "north", "south", "west"]
            for key in key_list:
                state_dict[key] = _bool_to_str(getattr(cell.info, key.upper()))
            
            return StateCell(block_id="minecraft:birch_fence", state=state_dict)
    elif layer == 4:
        # 接触网层：-1/1 -> 铁栏杆
        if cell.id == c.POWERED_RAIL_VALUE or cell.id == 1:
            assert isinstance(cell.info, RailPixelInfo), f"Expected RailPixelInfo for rail cell, got {type(cell.info)}"
            return StateCell(block_id="minecraft:iron_bars", 
                             state={
                                 "waterlogged": "false",
                                 "east": _bool_to_str(cell.info.direction in (RailDirection.EAST_WEST, RailDirection.NORTH_EAST, RailDirection.SOUTH_EAST)),
                                 "north": _bool_to_str(cell.info.direction in (RailDirection.SOUTH_NORTH, RailDirection.NORTH_EAST, RailDirection.NORTH_WEST)),
                                 "south": _bool_to_str(cell.info.direction in (RailDirection.SOUTH_NORTH, RailDirection.SOUTH_EAST, RailDirection.SOUTH_WEST)),
                                 "west": _bool_to_str(cell.info.direction in (RailDirection.EAST_WEST, RailDirection.NORTH_WEST, RailDirection.SOUTH_WEST))
                             })

def matrixcell_to_statecell_undersea(cell: MatrixCell, layer: int) -> StateCell | None:
    if layer == 0:
        # 地基层：铁轨->暗海晶石台阶，一阶包络线->海晶石砖楼梯，二阶包络线->淡蓝色染色玻璃
        # 998 -> 海晶石砖，999 -> 淡蓝色染色玻璃
        if cell.id == c.POWERED_RAIL_VALUE or cell.id == 1:
            return StateCell(block_id="minecraft:dark_prismarine_slab", state={
                "type": "top",
                "waterlogged": "false"
            })
        if cell.id > 900:
            if cell.id == c.ENVELOPE_CONFLICT_VALUE:
                # 999 -> 淡蓝色染色玻璃
                return StateCell(block_id="minecraft:light_blue_stained_glass", state={})
            if cell.id == c.POWERED_RAIL_ENVELOPE_VALUE:
                # 998 -> 海晶石砖
                return StateCell(block_id="minecraft:prismarine_bricks", state={})
        else:
            if cell.id >= 2:
                if cell.id % 4 in (2, 3):
                    # 一阶包络线->海晶石砖楼梯
                    assert isinstance(cell.info, EnvelopeInfo), f"Expected EnvelopeInfo for envelope cell, got {type(cell.info)}"
                    facing = cell.info.facing.name.lower()
                    shape = cell.info.shape.name.lower()
                                        
                    return StateCell(block_id="minecraft:prismarine_brick_stairs", 
                                        state={
                                        "facing": facing, 
                                        "half": "bottom", 
                                        "shape": shape, 
                                        "waterlogged": "false"
                                        })
                else:
                    # 二阶包络线->淡蓝色染色玻璃
                    return StateCell(block_id="minecraft:light_blue_stained_glass", state={})
    elif layer == 1:
        # 铁轨层：-1->动力铁轨，1->普通铁轨，二阶包络线->玻璃
        if cell.id == c.POWERED_RAIL_VALUE or cell.id == 1:
            assert isinstance(cell.info, RailPixelInfo), f"Expected RailPixelInfo for rail cell, got {type(cell.info)}"
            if cell.id == c.POWERED_RAIL_VALUE:
                assert cell.info.direction in (RailDirection.SOUTH_NORTH, RailDirection.EAST_WEST), f"Powered rail should only be straight, got direction {cell.info.direction}"
                return StateCell(block_id="minecraft:powered_rail", 
                                    state={
                                        "shape": cell.info.direction.name.lower(),
                                        "powered": "false",
                                        "waterlogged": "false"
                                })
            else:
                return StateCell(block_id="minecraft:rail", 
                                    state={
                                        "shape": cell.info.direction.name.lower(),
                                        "waterlogged": "false"
                                })
        elif 900 >= cell.id >= 2 and cell.id % 4 in (0, 1):
            # 二阶包络线->玻璃
            return StateCell(block_id="minecraft:glass", state={})
    elif layer == 2:
        # 二阶包络线->淡蓝色玻璃板
        if 900 >= cell.id >= 2 and cell.id % 4 in (0, 1):
            assert isinstance(cell.info, Envelope2FenceInfo), f"Expected Envelope2FenceInfo for envelope2 cell, got {type(cell.info)}"
            state_dict: Dict[str, object] = {"waterlogged": "false"}
            
            key_list = ["east", "north", "south", "west"]
            for key in key_list:
                state_dict[key] = _bool_to_str(getattr(cell.info, key.upper()))
            
            return StateCell(block_id="minecraft:light_blue_stained_glass_pane", state=state_dict)
    elif layer == 3:
        # 二阶包络线->玻璃
        if 900 >= cell.id >= 2 and cell.id % 4 in (0, 1):
            return StateCell(block_id="minecraft:glass", state={})
    elif layer == 4:
        # 接触网层：-1/1 -> 铁栏杆, 二阶包络线->淡蓝色染色玻璃, 999->暗海晶石台阶
        if cell.id == c.POWERED_RAIL_VALUE or cell.id == 1:
            assert isinstance(cell.info, RailPixelInfo), f"Expected RailPixelInfo for rail cell, got {type(cell.info)}"
            return StateCell(block_id="minecraft:iron_bars", 
                                state={
                                    "waterlogged": "false",
                                    "east": _bool_to_str(cell.info.direction in (RailDirection.EAST_WEST, RailDirection.NORTH_EAST, RailDirection.SOUTH_EAST)),
                                    "north": _bool_to_str(cell.info.direction in (RailDirection.SOUTH_NORTH, RailDirection.NORTH_EAST, RailDirection.NORTH_WEST)),
                                    "south": _bool_to_str(cell.info.direction in (RailDirection.SOUTH_NORTH, RailDirection.SOUTH_EAST, RailDirection.SOUTH_WEST)),
                                    "west": _bool_to_str(cell.info.direction in (RailDirection.EAST_WEST, RailDirection.NORTH_WEST, RailDirection.SOUTH_WEST))
                                })
        elif cell.id == c.ENVELOPE_CONFLICT_VALUE:
            return StateCell(block_id="minecraft:dark_prismarine_slab", state={
                "type": "top",
                "waterlogged": "false"
            })
        elif 900 >= cell.id >= 2 and cell.id % 4 in (0, 1):
            return StateCell(block_id="minecraft:light_blue_stained_glass", state={})
    elif layer == 5:
        # 天花板层：-1/1 -> 淡蓝色染色玻璃, 一阶包络线/998->玻璃
        # 二阶包络线->淡蓝色染色玻璃, 999->暗海晶石台阶（下半砖）
        if cell.id == c.POWERED_RAIL_VALUE or cell.id == 1:
            return StateCell(block_id="minecraft:light_blue_stained_glass", state={})
        elif cell.id == c.ENVELOPE_CONFLICT_VALUE:
            return StateCell(block_id="minecraft:dark_prismarine_slab", state={
                "type": "bottom",
                "waterlogged": "false"
            })
        elif cell.id == c.POWERED_RAIL_ENVELOPE_VALUE:
            return StateCell(block_id="minecraft:light_blue_stained_glass", state={})
        elif 900 >= cell.id >= 2:
            if cell.id % 4 in (2, 3):
                return StateCell(block_id="minecraft:light_blue_stained_glass", state={})
            else:
                return StateCell(block_id="minecraft:glass", state={})

def matrixcell_to_statecell(cell: MatrixCell, layer: int) -> StateCell | None:
    if chosen_template == TunnelTemplateType.ELEVATED:
        return matrixcell_to_statecell_elevated(cell, layer)
    # elif chosen_template == TunnelTemplateType.GROUND:
    #     return matrixcell_to_statecell_ground(cell, layer)
    # elif chosen_template == TunnelTemplateType.UNDERGROUND:
    #     return matrixcell_to_statecell_underground(cell, layer)
    elif chosen_template == TunnelTemplateType.UNDERSEA:
        return matrixcell_to_statecell_undersea(cell, layer)
    else:
        raise ValueError(f"Unsupported tunnel template type: {chosen_template}")

class MatrixBuilder:
    """Preprocess matrix cells into hashable objects with attached curve metadata."""

    def __init__(self, generator: BezierCurveGenerator) -> None:
        self.generator = generator

    def preprocess_matrix(self, matrix: List[List[int]]) -> List[List[MatrixCell]]:
        """Convert a raw matrix into a same-sized grid of MatrixCell objects."""
        if not matrix:
            return []

        width = len(matrix[0])
        for row in matrix:
            if len(row) != width:
                raise ValueError("matrix rows must have the same length")

        rail_lookup, envelope1_lookup, envelope2_lookup = self._build_info_lookups()
        min_x, min_y = self._get_matrix_origin()

        result: List[List[MatrixCell]] = []
        for y, row in enumerate(matrix):
            processed_row: List[MatrixCell] = []
            for x, value in enumerate(row):
                orig_pixel = (x + min_x, y + min_y)
                info = self._resolve_info(orig_pixel, value, rail_lookup, envelope1_lookup, envelope2_lookup)
                processed_row.append(MatrixCell(id=value, info=info))
            result.append(processed_row)

        return result

    def _get_matrix_origin(self) -> Tuple[int, int]:
        all_pixels = self._collect_all_curve_pixels()
        if not all_pixels:
            return 0, 0

        min_x = min(x for x, _ in all_pixels)
        min_y = min(y for _, y in all_pixels)
        return min_x, min_y

    def _build_info_lookups(
        self,
    ) -> Tuple[
        Dict[Pixel, RailPixelInfo],
        Dict[Pixel, EnvelopeInfo],
        Dict[Pixel, Envelope2FenceInfo],
    ]:
        rail_lookup: Dict[Pixel, RailPixelInfo] = {}
        envelope1_lookup: Dict[Pixel, EnvelopeInfo] = {}
        envelope2_lookup: Dict[Pixel, Envelope2FenceInfo] = {}

        for curve in self.generator.curves_list:
            rail_lookup.update(curve.rail.pixel_infos)
            envelope1_lookup.update(curve.envelope1_outer.envelope_infos)
            envelope1_lookup.update(curve.envelope1_inner.envelope_infos)
            envelope2_lookup.update(curve.envelope2_outer.envelope_infos)
            envelope2_lookup.update(curve.envelope2_inner.envelope_infos)

        return rail_lookup, envelope1_lookup, envelope2_lookup

    def _collect_all_curve_pixels(self) -> set[Pixel]:
        pixels: set[Pixel] = set()
        for curve in self.generator.curves_list:
            pixels.update(curve.rail.get_pixels())
            pixels.update(curve.envelope1_outer.get_pixels())
            pixels.update(curve.envelope1_inner.get_pixels())
            pixels.update(curve.envelope2_outer.get_pixels())
            pixels.update(curve.envelope2_inner.get_pixels())
        return pixels

    def _resolve_info(
        self,
        pixel: Pixel,
        value: int,
        rail_lookup: Dict[Pixel, RailPixelInfo],
        envelope1_lookup: Dict[Pixel, EnvelopeInfo],
        envelope2_lookup: Dict[Pixel, Envelope2FenceInfo],
    ) -> Optional[MatrixInfo]:
        if value > 900:
            return None

        if value in (-1, 1):
            return rail_lookup.get(pixel)

        if value >= 2:
            envelope_type = _decode_envelope_type(value)
            if envelope_type in ("envelope1_outer", "envelope1_inner"):
                return envelope1_lookup.get(pixel)
            if envelope_type in ("envelope2_outer", "envelope2_inner"):
                return envelope2_lookup.get(pixel)

        return None


def _decode_envelope_type(value: int) -> Optional[str]:
    if value < 2 or value > 900:
        return None

    type_index = (value - 2) % 4
    return {
        0: "envelope1_outer",
        1: "envelope1_inner",
        2: "envelope2_outer",
        3: "envelope2_inner",
    }[type_index]

def _freeze_state(value: object) -> object:
    if isinstance(value, dict):
        return frozenset((key, _freeze_state(inner_value)) for key, inner_value in sorted(value.items(), key=lambda item: str(item[0])))

    if isinstance(value, (list, tuple)):
        return tuple(_freeze_state(item) for item in value)

    if isinstance(value, set):
        return frozenset(_freeze_state(item) for item in value)

    return value

class SubwayRegion(Region):
    def __init__(self, matrix: List[List[int]], generator: "BezierCurveGenerator") -> None:
        super().__init__(sx=len(matrix[0]), 
                         sy=max(_layer_indices[chosen_template])+1, 
                         sz=len(matrix), 
                         name='SubwayRegion')
        self.generator = generator
        self.matrix = matrix
        self._palette_dict : Dict[StateCell, int] = {}
        
        # build MatrixCell grid with attached metadata for block state resolution
        self.matrix_cells = MatrixBuilder(generator).preprocess_matrix(matrix)

    def _generate_block_palette(self) -> None:
        air_cell = StateCell(block_id="minecraft:air", state={})
        self._palette_dict[air_cell] = 0  # Reserve ID 0 for air
        counter = 1
        
        self._blockstatepalette.append(air_cell.to_nbt())
        for row in self.matrix_cells:
            for cell in row:
                for layer in _layer_indices[chosen_template]:  # Process layers in order of priority
                    state_cell = matrixcell_to_statecell(cell, layer=layer)
                    if state_cell and state_cell not in self._palette_dict:
                        self._palette_dict[state_cell] = counter
                        nbt_obj = state_cell.to_nbt()
                        # print(f"Adding to palette: ID {counter} -> {nbt_obj.pretty_tree()}")
                        self._blockstatepalette.append(nbt_obj)
                        counter += 1
        
        blockstatebit = max(1, (counter - 1).bit_length())  # Calculate bits needed for palette indices
        # print(f"Total unique block states: {counter}, bits needed: {blockstatebit}")
        self.lazy_init_blockstate(blockstatebit=max(1, blockstatebit))  # Initialize block state array with appropriate bit length
    
    def _generate_block_array(self) -> None:
        assert self._blockstate is not None
        for row_index, row in enumerate(self.matrix_cells):
            for col_index, cell in enumerate(row):
                for layer in _layer_indices[chosen_template]:  # Process layers in order of priority
                    state_cell = matrixcell_to_statecell(cell, layer=layer)
                    if state_cell:
                        block_id = self._palette_dict[state_cell]  # Default to air if not found
                    else:
                        block_id = 0  # Air block ID
                    self._blockstate.insert(self._get_array_index(col_index, layer, row_index), block_id)
    def _build(self):
        self._generate_block_palette()
        self._generate_block_array()
    
def build_schematic(filename: str, matrix: List[List[int]], generator: "BezierCurveGenerator") -> None:
    nbtfile = nbt.NBTFile()
    
    nbtfile.tags.append(MetadataBuilder().build(
        ex=len(matrix[0]),
        ey=max(_layer_indices[chosen_template]) + 1,
        ez=len(matrix),
    ).get_nbt_tag())
    
    subway_region = SubwayRegion(matrix, generator)
    regions = nbt.TAG_Compound(name='Regions')
    regions.tags.append(subway_region.build_nbt_full())
    
    nbtfile.tags.append(regions)
    nbtfile.tags.append(nbt.TAG_Int(c.minecraft_dataversion, 'MinecraftDataVersion'))
    nbtfile.tags.append(nbt.TAG_Int(c.version, 'Version'))
    nbtfile.tags.append(nbt.TAG_Int(c.subversion, 'SubVersion'))

    
    # print('=' * 50)
    # print(f"Final NBT structure:\n{nbtfile.pretty_tree()}")
    # print('=' * 50)
    nbtfile.write_file(filename)