MATERIAL PRESET TOOL FOR MAYA
=============================

Build materials in a few clicks and save your own node setups as presets
to use again.


1. WHAT YOU NEED
----------------
- Autodesk Maya 2022 or newer
- Arnold for Maya (the "mtoa" plug-in)

To turn Arnold on:
  1. In Maya, open Windows > Settings/Preferences > Plug-in Manager.
  2. Find "mtoa".
  3. Check "Loaded" and "Auto load".


2. INSTALL
----------
  1. Unzip the folder. Keep all of its files together.
  2. Open Maya.
  3. Click the shelf tab where you want the button.
  4. Drag "drag_into_maya.py" from your file explorer into the Maya
     viewport.

The tool opens and a button marked "MAT" is added to your shelf. Click
that button any time to open the tool again.


3. BUILD A MATERIAL WITH THE DEFAULT PRESET
-------------------------------------------
  1. Under "Presets", select "Default Arnold PBR".
  2. Click "Browse" next to each texture and pick your image:

       Base Color    your color / albedo map
       Metalness     your metallic map
       Roughness     your roughness map
       Normal        your normal map

  3. Type a name in "Material name" (for example: wood).
  4. To apply the material right away, select your mesh (or faces) and
     leave "Assign to selected geometry" checked.
  5. Click "Build Material".

The nodes are created, connected and added to the Node Editor.

What gets built (using the name "wood"):

  wood_MAT         aiStandardSurface (the material)
  wood_SG          shading group
  wood_place2d     controls tiling for all four textures
  wood_color       Base Color texture   (sRGB)
  wood_metal       Metalness texture    (Raw)
  wood_roughness   Roughness texture    (Raw)
  wood_normal      Normal texture       (Raw)
  wood_aiNormal    aiNormalMap node

Spaces and symbols in a material name become underscores. A name that
starts with a number gets "mat_" in front.

You can leave texture boxes empty and add images to the file nodes later.
Before rendering, fill any empty file nodes or delete the ones you do not
need.


4. SAVE YOUR OWN PRESET
-----------------------
  1. Build or edit a material in the Node Editor.
  2. Select the material node.
  3. Under "Save a new preset", type a name in "Preset name".
  4. Check "Include texture file paths" only if you want the preset to
     remember your images. Leave it unchecked to make a blank template.
  5. Click "Save Selection as Preset".

The tool saves the selected node, its shading group and everything that
feeds into them, including settings and connections.

- Preset names can use letters, numbers, spaces, "-" and "_". Other
  characters are removed.
- Saving with an existing name asks before replacing that preset.


5. USE OR DELETE A SAVED PRESET
-------------------------------
To use one, select it in the list, add textures, type a material name and
click "Build Material". The texture boxes are named after the texture
nodes in your saved setup.

If a preset was saved with texture paths, the boxes are already filled.
Browse to pick a different image. Erasing a box does not remove the saved
image from the preset.

To delete one, select it and click "Delete Selected Preset". The default
preset cannot be replaced or deleted.


6. WHERE PRESETS ARE SAVED
--------------------------
Each preset is a .json file in a folder named "material_presets" inside
your Maya user folder. Usual locations:

  Windows   Documents\maya\material_presets
  macOS     ~/Library/Preferences/Autodesk/maya/material_presets
  Linux     ~/maya/material_presets

To share a preset, copy its .json file into the same folder on the other
computer, then reopen the tool. Texture paths saved in a preset only work
if the images are at the same location on that computer.


7. TROUBLESHOOTING
------------------
"Could not find" message during install
    Unzip the whole folder first, then drag "drag_into_maya.py" again.

"Build failed" or Arnold error
    Check that "mtoa" is loaded in the Plug-in Manager.

The material was not applied to my model
    Select the mesh or faces BEFORE clicking "Build Material", and check
    "Assign to selected geometry".

The normal map looks inverted
    For DirectX-style normal maps, turn on "Invert Y" on the aiNormalMap
    node.

A saved preset does not look the same
    Ramps, animation and custom attributes may not be fully restored.

I want to undo a build
    Press Ctrl+Z (Cmd+Z on macOS). You may need to press it more than
    once.

Any other error
    Open the Script Editor in Maya and copy the error message.


8. UPDATE OR REMOVE
-------------------
Update:  drag the new "drag_into_maya.py" into Maya. Keep it in the same
         folder as the new "scripts" folder. Your presets are kept.

Remove:  right-click the shelf button and delete it, then delete
         "material_preset_tool.py" from your Maya scripts folder
         (for example Documents\maya\2026\scripts). Delete the
         "material_presets" folder only if you no longer want your presets.


9. FOR DEVELOPERS (OPTIONAL)
----------------------------
You do not need this section to use the tool.

  1. In Visual Studio Code, use File > Open Folder and choose this folder.
  2. Install the recommended extensions:
       Python     ms-python.python
       Pylance    ms-python.vscode-pylance
       MayaCode   saviof.mayacode
  3. For Maya autocomplete, run in the terminal:
       pip install -r requirements-dev.txt
  4. To send code to Maya, run the line in "dev/open_command_port.mel" in
     Maya's Script Editor (MEL tab). Then use "Maya: Send Python Code to
     Maya" from the Command Palette. Only open this port while developing,
     because it lets programs send code into Maya.

The tool's code is in "scripts/material_preset_tool.py".

