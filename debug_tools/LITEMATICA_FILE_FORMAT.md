# Minecraft Litematica `.litematic` File Format

This document summarizes the Litematica schematic file format as implemented in the `maruohon/litematica` source code.

## Short Answer

Yes, I have network search capability. I used it together with the Litematica source code on GitHub to confirm the format.

A `.litematic` file is an NBT-based schematic file. In practice, it is a compound NBT document written and read through the same NBT data utilities used by Litematica.

## Sources Consulted

- Litematica repository: <https://github.com/maruohon/litematica>
- Litematica wiki: <https://github.com/maruohon/litematica/wiki>
- Relevant source files in `maruohon/litematica`:
  - `src/main/java/litematica/schematic/LitematicaSchematic.java`
  - `src/main/java/litematica/schematic/BaseSchematic.java`
  - `src/main/java/litematica/schematic/SchematicMetadata.java`
  - `src/main/java/litematica/schematic/SchematicRegion.java`
  - `src/main/java/litematica/schematic/SchematicType.java`
  - `src/main/java/litematica/schematic/util/SchematicFileUtils.java`

## High-Level Structure

The `.litematic` format is a compressed NBT schematic format with this general shape:

```text
ROOT_COMPOUND
├── Version : int
├── MinecraftDataVersion : int
├── Metadata : compound
└── Regions : compound
    ├── <region_name_1> : compound
    ├── <region_name_2> : compound
    └── ...
```

The file extension is `.litematic`, and the current save version in the implementation is `4`.

## Top-Level Tags

### `Version` (`int`)

Schematic format version. In the current implementation this is written by `LitematicaSchematic` and checked on read.

### `MinecraftDataVersion` (`int`)

Minecraft data version used for block state and metadata decoding.

### `Metadata` (`compound`)

General schematic metadata, written by `SchematicMetadata.write(...)`.

### `Regions` (`compound`)

A map of named regions. Each region is stored as its own compound tag.

## `Metadata` Compound

The metadata compound is handled by `SchematicMetadata`. Based on the implementation, it can include:

- `Name` (`string`)
- `Author` (`string`)
- `Description` (`string`)
- `SchematicVersion` (`int`)
- `TimeCreated` (`long`)
- `TimeModified` (`long`)
- `EnclosingSize` (`Vec3i-like compound/list representation`)
- `McDataVersion` (`int`)
- `McVersion` (`string`)
- `RegionCount` (`int`)
- `EntityCount` (`int`)
- `TotalVolume` (`long`)
- `TotalBlocks` (`long`)
- `BlockEntityCount` (`long`)
- `BlockTickCount` (`long`)
- `Origin` (`Vec3i-like compound/list representation`)
- `PreviewImageData` (`int[]`)

Not every field is necessarily present in every file. The writer only emits some fields when they have meaningful values.

## `Regions` Compound

Each entry in `Regions` is keyed by the region name. A region compound contains at least:

- `DataVersion` (`int`)
- `BlockStatePalette` (`list of compounds`)
- `BlockStates` (`long[]`)
- `Position` (`Vec3i-like compound/list representation`)
- `Size` (`Vec3i-like compound/list representation`)

Optional region payloads may also include:

- `TileEntities` (`list of compounds`)
- `PendingBlockTicks` (`list of compounds`)
- `Entities` (`list of compounds`)

### Region meaning

A region is a sub-volume inside the schematic. Litematica supports multiple regions in the same `.litematic` file.

## Block Storage

### Palette

`BlockStatePalette` is a list of block-state compounds. The palette defines the mapping between palette indices and actual block states.

The palette is written in the same litematica-specific format used by `BaseSchematic.writePaletteToLitematicaFormatTag(...)` and read by `BaseSchematic.readPaletteFromLitematicaFormatTag(...)`.

### Packed block data

`BlockStates` is a packed `long[]` containing palette indices for each block position in the region.

Conceptually:

- each block position maps to a palette entry index
- indices are packed into the `long[]`
- the packing width depends on the palette size

## Block Entities, Block Ticks, Entities

Litematica stores extra data per region as NBT lists:

- `TileEntities` or equivalent block-entity list
- `PendingBlockTicks`
- `Entities`

Each list entry is a compound tag.

## File Reading and Writing Behavior

The implementation reads and writes `.litematic` files through NBT compound data utilities:

- `SchematicFileUtils.readFromFile(...)` loads a compound NBT tree from disk.
- `LitematicaSchematic.write()` creates a compound root tag and writes metadata plus regions.

So the file is best thought of as a structured NBT document, not an ad-hoc custom binary format.

## Practical Notes for Builder Implementation

If you are building a `.litematic` writer, the minimum useful model is:

1. Root compound.
2. `Version` and `MinecraftDataVersion`.
3. `Metadata` compound.
4. `Regions` compound.
5. For each region:
   - write `DataVersion`
   - write palette as `BlockStatePalette`
   - write packed `BlockStates`
   - write `Position` and `Size`
   - optionally write entities, block entities, and block ticks

## Caveats

- This summary is based on the current Litematica source implementation and may not cover every historical version.
- Some low-level NBT serialization details are handled by the underlying NBT library, not by custom Litematica code.
- If you need byte-for-byte compatibility with other tools, it is worth validating against real `.litematic` files produced by Litematica.

## Suggested Next Step

If you want, I can next help you design the `builder.py` data model and write the first serializer that emits a valid `.litematic` NBT structure.
