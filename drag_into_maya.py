"""
Drag this file into the Maya viewport to install the Material Preset Tool.

It copies the tool into your Maya scripts folder, adds a button to the
current shelf and opens the tool. Drop it again to install an update.
"""

import importlib
import os
import shutil
import sys
import traceback

import maya.cmds as cmds
import maya.mel as mel

MODULE = "material_preset_tool"
BUTTON_TAG = "materialPresetToolButton"


def _copy_tool():
    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, "scripts", MODULE + ".py")
    if not os.path.isfile(source):
        raise IOError(
            "Could not find:\n{}\n\nUnzip the whole folder and keep its "
            "files together, then drag this file in again.".format(source))

    target_dir = os.path.normpath(cmds.internalVar(userScriptDir=True))
    if not os.path.isdir(target_dir):
        os.makedirs(target_dir)
    target = os.path.join(target_dir, MODULE + ".py")
    if not (os.path.exists(target) and os.path.samefile(source, target)):
        shutil.copy2(source, target)
    return target_dir


def _add_shelf_button():
    top = mel.eval("$materialPresetTmp = $gShelfTopLevel")
    shelf = cmds.tabLayout(top, query=True, selectTab=True)

    # Replace an older button instead of adding a duplicate.
    for child in cmds.shelfLayout(shelf, query=True, childArray=True) or []:
        if (cmds.objectTypeUI(child) == "shelfButton"
                and cmds.shelfButton(child, query=True,
                                     docTag=True) == BUTTON_TAG):
            cmds.deleteUI(child)

    cmds.shelfButton(
        parent=shelf,
        label="Material Presets",
        annotation="Open the Material Preset Tool",
        image="pythonFamily.png",
        imageOverlayLabel="MAT",
        sourceType="python",
        command="import {0}\n{0}.show()".format(MODULE),
        docTag=BUTTON_TAG,
    )


def _open_tool(script_dir):
    if script_dir in sys.path:
        sys.path.remove(script_dir)
    sys.path.insert(0, script_dir)
    sys.modules.pop(MODULE, None)  # Load the fresh copy, not a cached one.
    importlib.invalidate_caches()
    importlib.import_module(MODULE).show()


def onMayaDroppedPythonFile(*_):
    """Maya calls this when the file is dropped into the viewport."""
    try:
        script_dir = _copy_tool()
        _add_shelf_button()
        _open_tool(script_dir)
        cmds.inViewMessage(
            message="Material Preset Tool installed",
            position="midCenter", fade=True)
    except Exception as error:
        traceback.print_exc()
        cmds.confirmDialog(title="Install failed", message=str(error))
    finally:
        # Maya caches dropped files; forget this one so it can run again.
        sys.modules.pop(__name__, None)
