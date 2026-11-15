#target photoshop
app.displayDialogs = DialogModes.NO;

(function main() {
    var scriptFile = new File($.fileName);
    var posterDir = scriptFile.parent.parent;
    var masterPng = new File(posterDir + "/FYPPoster-F26-008-Patchwork-300DPI.png");
    var outPsd = new File(posterDir + "/FYPPoster-F26-008-Patchwork.psd");
    var outJpg = new File(posterDir + "/FYPPoster-F26-008-Patchwork.jpg");

    if (!masterPng.exists) {
        throw new Error("Master PNG not found: " + masterPng.fsName);
    }

    var origUnits = app.preferences.rulerUnits;
    app.preferences.rulerUnits = Units.INCHES;

    var doc = app.open(masterPng);
    doc.resizeImage(undefined, undefined, 300, ResampleMethod.NONE);

    // Name base layer cleanly and add print guides
    if (doc.layers.length > 0) {
        doc.layers[0].name = "Patchwork Poster Master (300 DPI)";
    }
    try {
        doc.guides.removeAll();
        doc.guides.add(Direction.VERTICAL, UnitValue(1.0, "in"));
        doc.guides.add(Direction.VERTICAL, UnitValue(11.25, "in"));
        doc.guides.add(Direction.VERTICAL, UnitValue(21.5, "in"));
        doc.guides.add(Direction.HORIZONTAL, UnitValue(0.9, "in"));
        doc.guides.add(Direction.HORIZONTAL, UnitValue(33.6, "in"));
    } catch (e) {}

    // Save Photoshop PSD master
    var psdOpts = new PhotoshopSaveOptions();
    psdOpts.layers = true;
    psdOpts.embedColorProfile = true;
    psdOpts.annotations = true;
    doc.saveAs(outPsd, psdOpts, false, Extension.LOWERCASE);

    // Export max-quality JPEG directly from the saved PSD document
    var jpgOpts = new JPEGSaveOptions();
    jpgOpts.quality = 12;
    jpgOpts.formatOptions = FormatOptions.STANDARDBASELINE;
    jpgOpts.embedColorProfile = true;
    doc.saveAs(outJpg, jpgOpts, true, Extension.LOWERCASE);

    var summary = doc.width.as("in") + "x" + doc.height.as("in") + "in @ " + doc.resolution + "dpi | layers=" + doc.layers.length;
    doc.close(SaveOptions.DONOTSAVECHANGES);
    app.preferences.rulerUnits = origUnits;
    return summary;
})();
