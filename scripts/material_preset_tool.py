"""
Material Preset Tool for Autodesk Maya
--------------------------------------
Save node networks from the Node Editor as presets and rebuild them later.

Usage (Script Editor, Python tab):
    import material_preset_tool
    material_preset_tool.show()

Requires Python 3 (Maya 2022+). The built-in preset requires Arnold (MtoA).
"""

import json
import os
import re

import maya.cmds as cmds
import maya.mel as mel

WINDOW = "materialPresetToolWin"
DEFAULT_NAME = "Default Arnold PBR"

# Node types that hold a texture path, and the attribute that stores it.
TEXTURE_ATTRS = {"file": "fileTextureName", "aiImage": "filename"}

# Scene bookkeeping nodes that should never be part of a preset.
EXCLUDED_TYPES = {
    "colorManagementGlobals", "materialInfo", "groupId", "groupParts",
    "partition", "displayLayer", "renderLayer", "nodeGraphEditorInfo",
    "hyperShadePrimaryNodeEditorSavedTabsInfo",
}

SKIP_ATTRS = {
    "message", "caching", "frozen", "nodeState", "isHistoricallyInteresting",
    "binMembership", "computedFileTextureNamePattern",
}

NUMERIC_TYPES = {
    "bool", "byte", "char", "short", "long", "enum", "float", "double",
    "doubleAngle", "doubleLinear", "time",
}


# ---------------------------------------------------------------------------
# Built-in default preset
# ---------------------------------------------------------------------------
def default_preset():
    """Return the built-in aiStandardSurface preset."""
    nodes = [
        {"id": "mat", "type": "aiStandardSurface", "label": "MAT", "attrs": {}},
        {"id": "sg", "type": "shadingEngine", "label": "SG", "attrs": {}},
        {"id": "uv", "type": "place2dTexture", "label": "place2d", "attrs": {}},
        {"id": "nrm", "type": "aiNormalMap", "label": "aiNormal", "attrs": {}},
    ]

    # id, label, UI title, color space, value used outside the texture
    textures = [
        ("color", "color", "Base Color", "sRGB", (0.5, 0.5, 0.5)),
        ("metal", "metal", "Metalness", "Raw", (0.0, 0.0, 0.0)),
        ("rough", "roughness", "Roughness", "Raw", (0.5, 0.5, 0.5)),
        ("nrmTex", "normal", "Normal", "Raw", (0.5, 0.5, 1.0)),
    ]
    for node_id, label, title, space, default in textures:
        nodes.append({
            "id": node_id,
            "type": "file",
            "label": label,
            "title": title,
            "attrs": {
                "ignoreColorSpaceFileRules": True,
                "defaultColorR": default[0],
                "defaultColorG": default[1],
                "defaultColorB": default[2],
                "colorSpace": space,
            },
        })

    connections = [
        ["mat", "outColor", "sg", "surfaceShader"],
        ["color", "outColor", "mat", "baseColor"],
        ["metal", "outColorR", "mat", "metalness"],
        ["rough", "outColorR", "mat", "specularRoughness"],
        ["nrmTex", "outColor", "nrm", "input"],
        ["nrm", "outValue", "mat", "normalCamera"],
    ]

    # Standard place2dTexture -> file hookups.
    same_name = [
        "coverage", "translateFrame", "rotateFrame", "mirrorU", "mirrorV",
        "stagger", "wrapU", "wrapV", "repeatUV", "offset", "rotateUV",
        "noiseUV", "vertexUvOne", "vertexUvTwo", "vertexUvThree",
        "vertexCameraOne",
    ]
    for tex in textures:
        file_id = tex[0]
        for attr in same_name:
            connections.append(["uv", attr, file_id, attr])
        connections.append(["uv", "outUV", file_id, "uvCoord"])
        connections.append(["uv", "outUvFilterSize", file_id, "uvFilterSize"])

    return {"version": 1, "name": DEFAULT_NAME,
            "nodes": nodes, "connections": connections}


# ---------------------------------------------------------------------------
# Preset storage
# ---------------------------------------------------------------------------
def preset_dir():
    path = os.path.join(cmds.internalVar(userAppDir=True), "material_presets")
    if not os.path.isdir(path):
        os.makedirs(path)
    return path


def clean_name(name):
    return re.sub(r"[^A-Za-z0-9_\- ]", "", name or "").strip()


def preset_path(name):
    return os.path.join(preset_dir(), name + ".json")


def list_presets():
    saved = sorted(
        os.path.splitext(f)[0]
        for f in os.listdir(preset_dir()) if f.lower().endswith(".json")
    )
    return [DEFAULT_NAME] + saved


def load_preset(name):
    if name == DEFAULT_NAME:
        return default_preset()
    with open(preset_path(name), "r", encoding="utf-8") as handle:
        return json.load(handle)


def write_preset(preset):
    with open(preset_path(preset["name"]), "w", encoding="utf-8") as handle:
        json.dump(preset, handle, indent=2)


# ---------------------------------------------------------------------------
# Capturing a network from the scene
# ---------------------------------------------------------------------------
def _is_preset_node(node, default_nodes):
    if node in default_nodes:
        return False
    node_type = cmds.nodeType(node)
    if node_type in EXCLUDED_TYPES:
        return False
    # Skip geometry, cameras, lights, etc. place3dTexture is the exception.
    inherited = cmds.nodeType(node, inherited=True) or []
    return "dagNode" not in inherited or node_type == "place3dTexture"


def collect_network(roots):
    """Return the roots, their shading groups, and everything upstream."""
    default_nodes = set(cmds.ls(defaultNodes=True) or [])
    stack = list(roots)
    for root in roots:
        stack.extend(cmds.listConnections(
            root, source=False, destination=True, type="shadingEngine") or [])

    found = []
    while stack:
        node = stack.pop(0)
        if node in found or not _is_preset_node(node, default_nodes):
            continue
        found.append(node)
        stack.extend(cmds.listConnections(
            node, source=True, destination=False) or [])
    return found


def _read_attrs(node, keep_textures):
    node_type = cmds.nodeType(node)
    if node_type == "shadingEngine":
        return {}

    texture_attr = TEXTURE_ATTRS.get(node_type)
    values = {}
    for attr in cmds.listAttr(node, multi=True, write=True) or []:
        leaf = attr.split(".")[-1].split("[")[0]
        if leaf in SKIP_ATTRS:
            continue
        if leaf == texture_attr and not keep_textures:
            continue
        plug = node + "." + attr
        try:
            attr_type = cmds.getAttr(plug, type=True)
            if attr_type == "string":
                value = cmds.getAttr(plug)
                if value:
                    values[attr] = value
            elif attr_type in NUMERIC_TYPES:
                value = cmds.getAttr(plug)
                # Always keep multi entries (ramps etc.) so they get recreated.
                if "[" not in attr and _is_default(node, leaf, value):
                    continue
                values[attr] = value
        except (RuntimeError, ValueError, TypeError):
            continue  # Some attributes cannot be read; ignore them.

    # Always record the color space, even if it matches Maya's default.
    if node_type == "file":
        values["colorSpace"] = cmds.getAttr(node + ".colorSpace")
        values["ignoreColorSpaceFileRules"] = True
    return values


def _is_default(node, attr, value):
    try:
        default = cmds.attributeQuery(attr, node=node, listDefault=True)
        return bool(default) and abs(float(value) - default[0]) < 1e-6
    except (RuntimeError, ValueError, TypeError):
        return False


def capture_preset(name, roots, keep_textures=False):
    nodes = collect_network(roots)
    if not nodes:
        raise ValueError("Select a material or shading nodes first.")

    # Strip the material's name from node labels so rebuilt names stay clean.
    materials = [
        n for n in nodes
        if cmds.listConnections(n, source=False, destination=True,
                                type="shadingEngine")
    ]
    base = re.sub(r"_?(MAT|mat|mtl)$", "", materials[0]) if materials else ""

    ids = {node: "n{}".format(i) for i, node in enumerate(nodes)}
    node_data, connections = [], []

    for node in nodes:
        label = node.split("|")[-1].split(":")[-1]
        if base and label.startswith(base + "_"):
            label = label[len(base) + 1:]
        node_data.append({
            "id": ids[node],
            "type": cmds.nodeType(node),
            "label": label,
            "attrs": _read_attrs(node, keep_textures),
        })

        pairs = cmds.listConnections(
            node, source=True, destination=False,
            plugs=True, connections=True) or []
        for dst, src in zip(pairs[0::2], pairs[1::2]):
            src_node, src_attr = src.split(".", 1)
            dst_attr = dst.split(".", 1)[1]
            if src_node in ids:
                connections.append(
                    [ids[src_node], src_attr, ids[node], dst_attr])

    return {"version": 1, "name": name,
            "nodes": node_data, "connections": connections}


# ---------------------------------------------------------------------------
# Building a network from a preset
# ---------------------------------------------------------------------------
def _ensure_arnold(preset):
    needs_arnold = any(re.match(r"ai[A-Z]", n["type"]) for n in preset["nodes"])
    if needs_arnold and not cmds.pluginInfo("mtoa", query=True, loaded=True):
        cmds.loadPlugin("mtoa")


def _create_node(node_type, name):
    if node_type == "shadingEngine":
        return cmds.sets(renderable=True, noSurfaceShader=True,
                         empty=True, name=name)

    classes = ":".join(cmds.getClassification(node_type) or []).split(":")
    if any(c.startswith("shader/surface") for c in classes):
        return cmds.shadingNode(node_type, asShader=True, name=name)
    if any(c.startswith("texture") for c in classes):
        if node_type == "file":
            return cmds.shadingNode(node_type, asTexture=True,
                                    isColorManaged=True, name=name)
        return cmds.shadingNode(node_type, asTexture=True, name=name)
    if any(c.startswith("utility") for c in classes):
        return cmds.shadingNode(node_type, asUtility=True, name=name)
    return cmds.createNode(node_type, name=name)


def _color_space(wanted):
    """Match a color space name against the active color config."""
    names = cmds.colorManagementPrefs(query=True, inputSpaceNames=True) or []
    aliases = {
        "sRGB": ["sRGB", "sRGB - Texture", "Utility - sRGB - Texture",
                 "sRGB Encoded Rec.709 (sRGB)"],
        "Raw": ["Raw", "Utility - Raw"],
    }
    for candidate in aliases.get(wanted, [wanted]):
        if candidate in names:
            return candidate
    return None


def _set_attr(node, attr, value):
    plug = node + "." + attr
    try:
        if not cmds.getAttr(plug, settable=True):
            return  # Locked or already driven by Maya (color management).
        if attr == "colorSpace" and cmds.nodeType(node) == "file":
            value = _color_space(value)
            if value is None:
                cmds.warning("Color space not found for " + node)
                return
        if isinstance(value, str):
            cmds.setAttr(plug, value, type="string")
        else:
            cmds.setAttr(plug, value)
    except (RuntimeError, ValueError, TypeError) as error:
        cmds.warning("Could not set {}: {}".format(plug, error))


def _attr_order(item):
    """Set the color rule flag first, then the texture, then the color space."""
    order = {"ignoreColorSpaceFileRules": 0,
             "fileTextureName": 2, "colorSpace": 3}
    return order.get(item[0], 1)


def build_preset(preset, material_name, textures=None, assign_to=None):
    """Create the preset's nodes. Returns {preset id: new node name}."""
    textures = textures or {}
    _ensure_arnold(preset)

    known = set(cmds.allNodeTypes())
    missing = sorted({n["type"] for n in preset["nodes"]} - known)
    if missing:
        raise ValueError("Unavailable node types: " + ", ".join(missing))

    created = {}
    cmds.undoInfo(openChunk=True, chunkName="buildMaterialPreset")
    try:
        for data in preset["nodes"]:
            name = "{}_{}".format(material_name, data["label"])
            node = _create_node(data["type"], name)
            created[data["id"]] = node

            attrs = dict(data.get("attrs", {}))
            if textures.get(data["id"]):
                attrs[TEXTURE_ATTRS[data["type"]]] = textures[data["id"]]
            for attr, value in sorted(attrs.items(), key=_attr_order):
                _set_attr(node, attr, value)

        for src_id, src_attr, dst_id, dst_attr in preset["connections"]:
            src = created[src_id] + "." + src_attr
            dst = created[dst_id] + "." + dst_attr
            try:
                if not cmds.isConnected(src, dst):
                    cmds.connectAttr(src, dst, force=True)
            except (RuntimeError, ValueError) as error:
                cmds.warning("Could not connect {} -> {}: {}".format(
                    src, dst, error))

        if assign_to:
            groups = [created[n["id"]] for n in preset["nodes"]
                      if n["type"] == "shadingEngine"]
            if groups:
                cmds.sets(assign_to, edit=True, forceElement=groups[0])
            else:
                cmds.warning("Preset has no shading group; nothing assigned.")
    finally:
        cmds.undoInfo(closeChunk=True)
    return created


def show_in_node_editor(nodes):
    """Open the Node Editor, add the new nodes and arrange them."""
    cmds.select(nodes, replace=True, noExpand=True)
    mel.eval("NodeEditorWindow;")

    def _graph():
        for panel in cmds.getPanel(scriptType="nodeEditorPanel") or []:
            editor = panel + "NodeEditorEd"
            if panel in (cmds.getPanel(visiblePanels=True) or []):
                for node in nodes:
                    cmds.nodeEditor(editor, edit=True, addNode=node)
                cmds.nodeEditor(editor, edit=True, layout=True)
                cmds.nodeEditor(editor, edit=True, frameAll=True)
                break

    cmds.evalDeferred(_graph, lowestPriority=True)


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------
class MaterialPresetUI(object):
    def __init__(self):
        self.preset = None
        self.texture_fields = {}

    def show(self):
        if cmds.window(WINDOW, exists=True):
            cmds.deleteUI(WINDOW)
        cmds.window(WINDOW, title="Material Preset Tool",
                    widthHeight=(470, 560))
        cmds.scrollLayout(childResizable=True)
        cmds.columnLayout(adjustableColumn=True, rowSpacing=6,
                          columnOffset=("both", 8))

        cmds.text(label="Presets", align="left", font="boldLabelFont")
        self.preset_list = cmds.textScrollList(
            height=120, selectCommand=self.on_select)
        cmds.button(label="Delete Selected Preset", command=self.on_delete)

        cmds.separator(height=10)
        cmds.text(label="Textures (optional, can be added later)",
                  align="left", font="boldLabelFont")
        self.texture_column = cmds.columnLayout(adjustableColumn=True)
        cmds.setParent("..")

        cmds.separator(height=10)
        self.name_field = cmds.textFieldGrp(
            label="Material name", text="newMaterial",
            columnWidth2=(100, 300), adjustableColumn=2)
        self.assign_box = cmds.checkBox(
            label="Assign to selected geometry", value=True)
        cmds.button(label="Build Material", height=36, command=self.on_build)

        cmds.separator(height=14)
        cmds.text(label="Save a new preset", align="left",
                  font="boldLabelFont")
        cmds.text(label="Select a material (or specific nodes), then save. "
                        "Upstream nodes are included automatically.",
                  align="left", wordWrap=True)
        self.save_field = cmds.textFieldGrp(
            label="Preset name", columnWidth2=(100, 300), adjustableColumn=2)
        self.keep_box = cmds.checkBox(
            label="Include texture file paths", value=False)
        cmds.button(label="Save Selection as Preset", height=30,
                    command=self.on_save)

        self.refresh(DEFAULT_NAME)
        cmds.showWindow(WINDOW)

    # -- helpers ------------------------------------------------------------
    def selected_name(self):
        items = cmds.textScrollList(
            self.preset_list, query=True, selectItem=True)
        return items[0] if items else None

    def refresh(self, select=DEFAULT_NAME):
        names = list_presets()
        cmds.textScrollList(self.preset_list, edit=True, removeAll=True)
        cmds.textScrollList(self.preset_list, edit=True, append=names)
        cmds.textScrollList(
            self.preset_list, edit=True,
            selectItem=select if select in names else DEFAULT_NAME)
        self.on_select()

    def on_select(self, *_):
        name = self.selected_name()
        if not name:
            return
        for child in cmds.columnLayout(
                self.texture_column, query=True, childArray=True) or []:
            cmds.deleteUI(child)
        self.texture_fields = {}
        self.preset = None
        try:
            self.preset = load_preset(name)
        except (IOError, ValueError) as error:
            cmds.warning("Could not load preset: {}".format(error))
            return

        for data in self.preset["nodes"]:
            attr = TEXTURE_ATTRS.get(data["type"])
            if not attr:
                continue
            field = cmds.textFieldButtonGrp(
                parent=self.texture_column,
                label=data.get("title", data["label"]),
                text=data.get("attrs", {}).get(attr, ""),
                buttonLabel="Browse",
                columnWidth3=(100, 260, 60), adjustableColumn=2)
            cmds.textFieldButtonGrp(
                field, edit=True,
                buttonCommand=lambda f=field: self.on_browse(f))
            self.texture_fields[data["id"]] = field

    # -- callbacks ----------------------------------------------------------
    def on_browse(self, field):
        start = cmds.workspace(query=True, rootDirectory=True)
        result = cmds.fileDialog2(
            fileMode=1, caption="Choose Texture", startingDirectory=start,
            fileFilter="Images (*.png *.jpg *.jpeg *.tif *.tiff *.exr *.tga "
                       "*.tx *.hdr);;All Files (*.*)")
        if result:
            cmds.textFieldButtonGrp(field, edit=True, text=result[0])

    def on_build(self, *_):
        if not self.preset:
            cmds.warning("Choose a preset first.")
            return
        name = cmds.textFieldGrp(self.name_field, query=True, text=True)
        name = re.sub(r"\W", "_", name.strip()) or "newMaterial"
        if name[0].isdigit():
            name = "mat_" + name

        textures = {
            node_id: cmds.textFieldButtonGrp(
                field, query=True, text=True).strip()
            for node_id, field in self.texture_fields.items()
        }

        # Grab the geometry before node creation changes the selection.
        targets = []
        if cmds.checkBox(self.assign_box, query=True, value=True):
            for item in cmds.ls(selection=True, long=True) or []:
                is_face = ".f[" in item
                is_surface = cmds.ls(item, dagObjects=True,
                                     type=["mesh", "nurbsSurface"])
                if is_face or ("." not in item and is_surface):
                    targets.append(item)

        try:
            created = build_preset(self.preset, name, textures, targets)
        except (RuntimeError, ValueError) as error:
            cmds.confirmDialog(title="Build failed", message=str(error))
            return
        show_in_node_editor(list(created.values()))

    def on_save(self, *_):
        name = clean_name(
            cmds.textFieldGrp(self.save_field, query=True, text=True))
        if not name:
            cmds.warning("Enter a preset name.")
            return
        if name.lower() == DEFAULT_NAME.lower():
            cmds.warning("The built-in preset cannot be overwritten.")
            return
        if os.path.exists(preset_path(name)) and cmds.confirmDialog(
                title="Overwrite?",
                message="Overwrite the preset '{}'?".format(name),
                button=["Overwrite", "Cancel"], cancelButton="Cancel",
                dismissString="Cancel") != "Overwrite":
            return

        roots = cmds.ls(selection=True) or []
        keep = cmds.checkBox(self.keep_box, query=True, value=True)
        try:
            write_preset(capture_preset(name, roots, keep))
        except (IOError, RuntimeError, ValueError) as error:
            cmds.confirmDialog(title="Save failed", message=str(error))
            return
        self.refresh(name)

    def on_delete(self, *_):
        name = self.selected_name()
        if not name or name == DEFAULT_NAME:
            cmds.warning("Select a saved preset to delete.")
            return
        if cmds.confirmDialog(
                title="Delete preset",
                message="Delete '{}'?".format(name),
                button=["Delete", "Cancel"], cancelButton="Cancel",
                dismissString="Cancel") == "Delete":
            os.remove(preset_path(name))
            self.refresh()


_ui = None


def show():
    global _ui
    _ui = MaterialPresetUI()
    _ui.show()


if __name__ == "__main__":
    show()
