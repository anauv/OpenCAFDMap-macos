// Engine module: E-Sys's Coding screen (Expert Mode > Coding), for the app's Vehicle and Coding screens.
//
// It only presses E-Sys's own buttons (by their automation names) and reads E-Sys's own trees, so every check,
// question and progress window is E-Sys's (they reach the app through state.dialogs).
//
//   coding.state                      what the Coding screen shows: FA, SVT (ECUs), which actions are available
//   coding.run {action}               readFa | readSvt | readCodingData | codeNcd | code | codeDefault (the selected ECUs)
//   coding.select {ecus: [index]}     select ECUs in the SVT (by their index in coding.state.svt)
//   coding.ncds {limit}               the newest NCD files in E-Sys's data folder (to open in the FDL editor)
(function (engine) {
  var Sw = javax.swing, File = java.io.File;
  var ACTIONS = {
    readFa: "Button-ReadFa-Coding", readSvt: "Button-ReadSvtActualVcm-Coding",
    readCodingData: "Button-ReadConfigData-Coding", codeNcd: "Button-CodeNcd-Coding", code: "Button-Code-Coding",
    codeDefault: "Button-CodeDefaultValues-Coding"
  };

  function ensureOpen() {
    if (String(engine.controller().getCurrentModule()) === "Coding") return;
    var m = engine.moduleButtons().filter(function (x) { return x.id === "Coding"; })[0];
    if (!m) throw "This E-Sys has no Coding screen";
    m.button.doClick();
  }
  function tree(name, depth) {
    var t = engine.findByName(name);
    if (!t.getModel() || !t.getModel().getRoot()) return [];
    return engine.tree.nodes(t, t.getModel().getRoot(), [], depth || 1);
  }

  engine.op("coding.state", function () {
    ensureOpen();
    var actions = {};
    Object.keys(ACTIONS).forEach(function (k) {
      try { actions[k] = engine.findByName(ACTIONS[k]).isEnabled(); } catch (e) { actions[k] = false; }
    });
    var svtTree = engine.findByName("Tree-Svt-Coding");
    var fa = "";
    try { fa = String(engine.findByName("Textfield-Fa-Coding").getText() || ""); } catch (e) {}
    return { fa: fa, faTree: tree("Tree-Fa-Coding", 3), svt: tree("Tree-Svt-Coding", 1),
             selected: engine.tree.selected(svtTree), actions: actions,
             connected: !!Java.type("com.bmw.esys.domain.psdz.PsdzConnection").isConnected() };
  }, { ui: true });

  engine.op("coding.select", function (a) {
    ensureOpen();
    var t = engine.findByName("Tree-Svt-Coding");
    var paths = (a.ecus || []).map(function (i) { return engine.tree.pathOf(t, [i]); });
    t.setSelectionPaths(Java.to(paths, "javax.swing.tree.TreePath[]"));
    return engine.tree.selected(t);
  }, { ui: true });

  // E-Sys's buttons open their own dialogs and progress windows; this returns as soon as the button is pressed
  engine.op("coding.run", function (a) {
    ensureOpen();
    var name = ACTIONS[a.action];
    if (!name) throw "unknown action " + a.action;
    var b = engine.findByName(name);
    if (!b.isEnabled()) throw b.getText() + " is not available now";
    Sw.SwingUtilities.invokeLater(function () { b.doClick(); });   // don't hold the call while E-Sys works
    return true;
  }, { ui: true });

  engine.op("coding.ncds", function (a) {
    var home = new File(String(java.lang.System.getProperty("ocm.datadir") || ""));
    var out = [];
    ["NCD", "CAF"].forEach(function (sub) {
      var d = new File(home, sub);
      (function walk(dir, depth) {
        var fs = dir.listFiles();
        if (!fs) return;
        for (var i = 0; i < fs.length; i++) {
          if (fs[i].isDirectory() && depth < 3) walk(fs[i], depth + 1);
          else if (/\.ncd$/i.test(String(fs[i].getName()))) out.push({ path: String(fs[i].getPath()), name: String(fs[i].getName()), modified: Number(fs[i].lastModified()) });
        }
      })(d, 0);
    });
    out.sort(function (x, y) { return y.modified - x.modified; });
    return out.slice(0, a.limit || 200);
  });
});
