// Engine module: E-Sys's FDL editor (the open NCD or CAF), for the app's coding editor.
//
// Works on E-Sys's own FDL-Editor module and tree: a value is changed with FDLController.setValue, exactly like
// picking it from E-Sys's drop-down; saving is E-Sys's own save. Labels (aktiv / nicht_aktiv, Kommentar, Ausgelesen)
// are the names OpenLauncher's agent put on the tree.
//
//   fdl.open {file}                    open an NCD/CAF in the FDL-Editor
//   fdl.info                           {file, dirty, cafd, ecu, version}
//   fdl.tree {path, depth}             nodes below path; function nodes carry fn: true
//   fdl.function {path}                {name, comment, current, raw, values: [{name, hex, current}]}
//   fdl.set {path, value | hex}        pick a value (by name) or set raw bytes
//   fdl.save | fdl.saveAs {file}
(function (engine) {
  var Sw = javax.swing, Awt = java.awt, File = java.io.File;

  function cn(o) { return o ? String(o.getClass().getName()) : ""; }
  function uoOf(node) { try { return node.getUserObjectNoWrapper(); } catch (e) { return node.getUserObject(); } }
  function padHex(s, n) { s = String(s || "").toUpperCase(); while (s.length < n) s = "0" + s; return s; }
  function hexOf(tval) {
    if (!tval) return "";
    var uvs = tval.getUnitVal(), s = "";
    if (!uvs) return "";
    for (var i = 0; i < uvs.size(); i++) {
      var b = uvs.get(i).getValue();
      if (!b) continue;
      for (var j = 0; j < b.length; j++) { var x = (b[j] & 0xFF).toString(16).toUpperCase(); s += x.length < 2 ? "0" + x : x; }
    }
    return s;
  }
  function module() {
    var mc = engine.controller().getCachedModules().get("FDLEditor");
    if (!mc) throw "The FDL-Editor isn't open: open an NCD first";
    return mc;
  }
  function findTree() {
    var view = module().getView(), hit = null;
    try { if (engine.shared.label) engine.shared.label(view); } catch (eL) {}   // OpenLauncher's names (agent.js)
    (function walk(c) {
      if (hit || !c) return;
      if (c instanceof Sw.JTree) {
        try { if (/caf1\.Caf1$/.test(cn(uoOf(c.getModel().getRoot())))) { hit = c; return; } } catch (e) {}
      }
      if (c instanceof Awt.Container) { var k = c.getComponents(); for (var i = 0; i < k.length; i++) walk(k[i]); }
    })(view);
    if (!hit) throw "No NCD or CAF is open in the FDL-Editor";
    return hit;
  }
  function isFn(node) { var u = uoOf(node); return !!(u && u.getStorageInfo && u.getInterpretation); }
  function fileHandling() { return module().getControllerFileHandling(); }

  engine.op("fdl.open", function (a) {
    var f = new File(String(a.file));
    if (!f.isFile()) throw "Not found: " + a.file;
    var m = new java.util.HashMap();
    m.put("file", f);
    Java.type("com.bmw.esys.gui.control.EsysController").openModule("FDLEditor", "module.section.editors", m);
    return true;
  }, { ui: true });

  engine.op("fdl.info", function () {
    var fh = null, tree = null;
    try { fh = fileHandling(); tree = findTree(); } catch (e) { return { open: false }; }
    var caf = uoOf(tree.getModel().getRoot()), h = caf.getSweHeader(), id = h ? h.getCafIdent() : null;
    return { open: true, file: engine.str(fh.getSavedFile() ? fh.getSavedFile().getPath() : fh.getFileName()), dirty: !!fh.isDirty(),
             ecu: h ? engine.str(h.getEcuName()) : null, cafd: id ? padHex(id.getId(), 8) : null,
             version: id ? padHex(id.getMainVersion(), 3) + "_" + padHex(id.getSubVersion(), 3) + "_" + padHex(id.getPatchVersion(), 3) : null };
  }, { ui: true });

  engine.op("fdl.tree", function (a) {
    var t = findTree(), m = t.getModel(), path = a.path || [], node = engine.tree.nodeAt(t, path), out = [];
    function list(n, p, depth) {
      var res = [];
      for (var i = 0; i < m.getChildCount(n); i++) {
        var c = m.getChild(n, i), cp = p.concat([i]);
        var e = { label: engine.tree.label(t, c), path: cp, count: m.getChildCount(c), fn: isFn(c) };
        if (e.fn) { try { var it = uoOf(c).getInterpretation(); e.current = it && it.getParamName() ? String(it.getParamName()) : null; } catch (x) {} }
        if (depth > 1 && e.count && !e.fn) e.children = list(c, cp, depth - 1);
        res.push(e);
      }
      return res;
    }
    out = list(node, path, Math.max(1, Math.min(a.depth || 1, 4)));
    return { root: engine.tree.label(t, node), nodes: out };
  }, { ui: true });

  // every function of the open NCD, flat (for a searchable list): [{path, group, label, name, current, values}]
  engine.op("fdl.functions", function () {
    var t = findTree(), m = t.getModel(), out = [];
    (function walk(n, p, group) {
      for (var i = 0; i < m.getChildCount(n); i++) {
        var c = m.getChild(n, i), cp = p.concat([i]), u = uoOf(c);
        if (isFn(c)) {
          var it = u.getInterpretation(), cps = u.getCondParam();
          out.push({ path: cp, group: group, label: engine.tree.label(t, c), name: engine.str(u.getName()),
                     current: it && it.getParamName() ? String(it.getParamName()) : null,
                     raw: it ? hexOf(it.getValues()) : "", values: cps ? cps.size() : 0 });
        } else if (m.getChildCount(c)) {
          var g = group;
          if (u && u.getAddress) g = engine.tree.label(t, c);
          walk(c, cp, g);
        }
      }
    })(m.getRoot(), [], null);
    return out;
  }, { ui: true });

  function wrappers(fnode) {
    var res = { enumNode: null, rawNode: null, comment: null };
    for (var i = 0; i < fnode.getChildCount(); i++) {
      var c = fnode.getChildAt(i), u = uoOf(c);
      if (/TInterpretations$/.test(cn(u))) {
        for (var j = 0; j < c.getChildCount(); j++) {
          var w = c.getChildAt(j).getUserObject();
          if (!/AttributeWrapper$/.test(cn(w))) continue;
          if (/SimpleEnumerationFormat$/.test(cn(w.getFormat()))) res.enumNode = c.getChildAt(j);
          if (/TValueFormat$/.test(cn(w.getFormat()))) res.rawNode = c.getChildAt(j);
        }
      }
    }
    try { var fn = uoOf(fnode); res.comment = fn.getComment ? engine.str(fn.getComment()) : null; } catch (e) {}
    return res;
  }

  engine.op("fdl.function", function (a) {
    var t = findTree(), node = engine.tree.nodeAt(t, a.path || []);
    if (!isFn(node)) throw "That's not a function";
    var fn = uoOf(node), it = fn.getInterpretation(), cur = it ? hexOf(it.getValues()) : "";
    var values = [], cps = fn.getCondParam();
    for (var i = 0; cps && i < cps.size(); i++) {
      var cp = cps.get(i), hx = hexOf(cp.getValues());
      values.push({ name: engine.str(cp.getParamName()), hex: hx, current: hx === cur });
    }
    var si = fn.getStorageInfo(), w = wrappers(node);
    return { name: engine.str(fn.getName()), label: engine.tree.label(t, node), comment: w.comment,
             current: it && it.getParamName() ? engine.str(it.getParamName()) : null, raw: cur, values: values,
             start: si && si.getStart() ? si.getStart().intValue() : null, end: si && si.getEnd() ? si.getEnd().intValue() : null,
             mask: si && si.getMask() ? engine.str(si.getMask().getValue()) : null, editable: !!(w.enumNode || w.rawNode) };
  }, { ui: true });

  engine.op("fdl.set", function (a) {
    var t = findTree(), node = engine.tree.nodeAt(t, a.path || []);
    if (!isFn(node)) throw "That's not a function";
    var fn = uoOf(node), w = wrappers(node), mc = module(), target;
    var ctl = typeof mc.getFDLController === "function" ? mc.getFDLController() : mc;   // 25.x wraps it, 22.x doesn't
    if (a.value !== undefined && a.value !== null) {
      if (!w.enumNode) throw "This function has no value list; set raw bytes instead";
      // the value as listed (wert_01 aktiv [...]) or just its name (aktiv); E-Sys takes the listed name
      var want = String(a.value), cps = fn.getCondParam(), name = null;
      for (var i = 0; cps && i < cps.size() && name === null; i++) {
        var pn = String(cps.get(i).getParamName() || "");
        var short = pn.replace(/^\*?\s*wert_\d+\s+/, "").replace(/\s*\[[^\]]*\]$/, "");
        if (pn === want || short === want) name = pn;
      }
      if (name === null) throw "No value " + want + " for this function";
      target = w.enumNode;
      t.setSelectionPath(new Sw.tree.TreePath(target.getPath()));
      ctl.setValue(target.getUserObject(), name);
    } else {
      if (!w.rawNode) throw "This function has no raw value field";
      var hex = String(a.hex || "").replace(/[^0-9A-Fa-f]/g, "").toUpperCase();
      if (!hex || hex.length % 2) throw "Raw value: whole bytes in hex, e.g. 01 or 0A 0B";
      var wr = w.rawNode.getUserObject(), fmt = wr.getFormat(), bytes = hex.match(/../g), text = null;
      [bytes.join(" "), bytes.join(""), bytes.join(", "), bytes.join(",")].forEach(function (cand) {
        if (text === null) { try { if (hexOf(fmt.parseObject(cand)) === hex) text = cand; } catch (e) {} }
      });
      if (text === null) throw "E-Sys didn't accept " + hex;
      target = w.rawNode;
      t.setSelectionPath(new Sw.tree.TreePath(target.getPath()));
      ctl.setValue(wr, text);
    }
    var parent = target.getParent();
    for (var k = 0; k < parent.getChildCount(); k++) t.getModel().nodeChanged(parent.getChildAt(k));
    t.getModel().nodeChanged(node);
    var it = fn.getInterpretation();
    return { current: it && it.getParamName() ? engine.str(it.getParamName()) : null, raw: it ? hexOf(it.getValues()) : "" };
  }, { ui: true });

  // cheat codes for the open NCD, checked like the pane in E-Sys does (esys/cheatsheet.js)
  function cheat() {
    if (!engine.shared || !engine.shared.cheat) throw "Cheat codes aren't available in this E-Sys";
    return engine.shared.cheat;
  }
  engine.op("fdl.cheats", function (a) {
    if (a && a.reload) cheat().reload();
    return cheat().codes(findTree());
  }, { ui: true });
  engine.op("fdl.applyCheat", function (a) { return cheat().apply(findTree(), a.index, a.desc); }, { ui: true });

  engine.op("fdl.save", function () { fileHandling().save(); return true; }, { ui: true });
  engine.op("fdl.saveAs", function (a) { fileHandling().saveAs(new File(String(a.file))); return true; }, { ui: true });
});
