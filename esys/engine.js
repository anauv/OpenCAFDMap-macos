// OpenLauncher engine bridge: lets the OpenLauncher app (SwiftUI) use this E-Sys as its engine.
//
// A small HTTP server on 127.0.0.1 (random port, random token) inside E-Sys. The app reads the port and token from
// the engine file (-Docm.engineFile) and calls:
//
//   POST /v1/call   {"op": "<module>.<name>", "args": {...}}  -> {"ok": true, "result": ...} | {"ok": false, "error": "..."}
//   GET  /v1/state                                             -> connection, current module, open dialogs, window mode
//
// Every request needs the header X-OpenLauncher-Token. Nothing listens on other interfaces.
//
// Extending: an op is a function(args) registered with engine.op(name, fn, {ui: true}) (ui: run on Swing's event
// thread). Modules live in esys/engine/*.js; each is function (engine) { engine.op(...) } and is loaded at start.
// The generic "ui.*" ops drive E-Sys's own screens by the automation names E-Sys gives its components
// (com/bmw/esys/gui/names/*.properties in esysGui.jar, e.g. Button-ReadFa-Coding), so a new app screen often needs
// no new code here: it opens the E-Sys module and clicks, fills and reads E-Sys's own components, which keeps every
// E-Sys rule and check in place.
//
// Engine mode (-Docm.engine.hidden=1, or ui.window {"mode": "engine"}): E-Sys's window and its dialogs are moved
// off screen (not hidden: a hidden window takes its open dialogs with it, which breaks E-Sys's own questions); the app shows them (state.dialogs) and answers them (ui.answer). ui.window {"mode": "classic"}
// brings the window and every dialog back, for anything the app has no screen for yet.
(function (api) {
  var log = api.log;
  var Sw = javax.swing, Awt = java.awt, File = java.io.File, System = java.lang.System;
  var VERSION = 1;

  function cls(name) { try { return java.lang.Class.forName(name); } catch (e) { return null; } }
  function field(obj, clazz, name) { var f = clazz.getDeclaredField(name); f.setAccessible(true); return f.get(obj); }
  function fieldOf(obj, name) {
    for (var c = obj.getClass(); c; c = c.getSuperclass()) {
      try { var f = c.getDeclaredField(name); f.setAccessible(true); return f.get(obj); } catch (e) {}
    }
    throw "no field " + name + " in " + obj.getClass().getName();
  }
  function str(x) { return x === null || x === undefined ? null : String(x); }

  // ------------------------------------------------------------------ ops
  var ops = {};
  var engine = {
    log: log, shared: api.shared || {}, cls: cls, field: field, fieldOf: fieldOf, str: str,
    op: function (name, fn, opts) { ops[name] = { fn: fn, ui: !!(opts && opts.ui) }; },
    onEdt: onEdt, frame: esysFrame, controller: esysController, findByName: findByName, describe: describe,
    windows: windows
  };

  function onEdt(fn) {
    if (Sw.SwingUtilities.isEventDispatchThread()) return fn();
    var out = { v: null, e: null };
    Sw.SwingUtilities.invokeAndWait(function () { try { out.v = fn(); } catch (e) { out.e = e; } });
    if (out.e) throw out.e;
    return out.v;
  }

  function esysController() {
    return field(null, cls("com.bmw.esys.gui.control.EsysController"), "instance");
  }
  function esysFrame() {
    var F = cls("com.bmw.esys.gui.control.EsysFrame");
    var wins = Awt.Frame.getFrames();
    for (var i = 0; i < wins.length; i++) if (F.isInstance(wins[i])) return wins[i];
    return null;
  }
  function windows() { return Java.from(Awt.Window.getWindows()); }

  // ------------------------------------------------------------------ components
  function walk(comp, fn) {
    if (!comp) return null;
    var r = fn(comp);
    if (r) return r;
    if (comp instanceof Sw.JMenu) {
      var items = comp.getMenuComponents();
      for (var m = 0; m < items.length; m++) { var rm = walk(items[m], fn); if (rm) return rm; }
    }
    if (comp instanceof Awt.Container) {
      var kids = comp.getComponents();
      for (var i = 0; i < kids.length; i++) { var rk = walk(kids[i], fn); if (rk) return rk; }
    }
    return null;
  }
  // The component with this automation name (Component.getName), in E-Sys's window or one of its dialogs.
  // Showing components win over hidden ones (an E-Sys module keeps its old views).
  // visible inside its window (the window itself may be hidden in engine mode)
  function shown(c) {
    for (var p = c; p && !(p instanceof Awt.Window); p = p.getParent()) if (!p.isVisible()) return false;
    return true;
  }
  function findByName(name, root) {
    var hidden = null;
    var roots = root ? [root] : [esysFrame()].concat(windows());
    for (var i = 0; i < roots.length; i++) {
      var hit = walk(roots[i], function (c) {
        if (String(c.getName()) !== name) return null;
        if (shown(c)) return c;
        if (!hidden) hidden = c;
        return null;
      });
      if (hit) return hit;
    }
    if (hidden) return hidden;
    throw "E-Sys has no component " + name + " here (open its module first)";
  }

  function textOf(c) {
    try {
      if (c instanceof Sw.text.JTextComponent) return str(c.getText());
      if (c instanceof Sw.AbstractButton || c instanceof Sw.JLabel) return str(c.getText());
    } catch (e) {}
    return null;
  }
  function describe(c) {
    var d = { name: str(c.getName()), kind: String(c.getClass().getSimpleName()), enabled: c.isEnabled(), showing: shown(c) };
    var t = textOf(c);
    if (t !== null) d.text = t.replace(/<[^>]+>/g, "");
    if (c instanceof Sw.AbstractButton) { d.selected = c.isSelected(); try { d.tip = str(c.getToolTipText()); } catch (e) {} }
    if (c instanceof Sw.JComboBox) {
      d.items = [];
      for (var i = 0; i < c.getItemCount(); i++) d.items.push(String(c.getItemAt(i)));
      d.value = c.getSelectedItem() === null ? null : String(c.getSelectedItem());
    }
    return d;
  }

  // ------------------------------------------------------------------ trees
  function nodeLabel(tree, node) {
    var r = tree.getCellRenderer();
    try {
      var comp = r.getTreeCellRendererComponent(tree, node, false, false, tree.getModel().isLeaf(node), 0, false);
      var t = textOf(comp);
      if (t) return t.replace(/<[^>]+>/g, "");
    } catch (e) {}
    return String(node);
  }
  function nodeAt(tree, path) {
    var m = tree.getModel(), n = m.getRoot();
    for (var i = 0; i < (path || []).length; i++) {
      if (path[i] >= m.getChildCount(n)) throw "no tree node at " + JSON.stringify(path);
      n = m.getChild(n, path[i]);
    }
    return n;
  }
  function treePathOf(tree, path) {
    var m = tree.getModel(), n = m.getRoot(), objs = [n];
    for (var i = 0; i < (path || []).length; i++) { n = m.getChild(n, path[i]); objs.push(n); }
    return new Sw.tree.TreePath(Java.to(objs, "java.lang.Object[]"));
  }
  function treeNodes(tree, node, path, depth) {
    var m = tree.getModel(), out = [];
    var n = m.getChildCount(node);
    for (var i = 0; i < n; i++) {
      var c = m.getChild(node, i), p = path.concat([i]);
      var e = { label: nodeLabel(tree, c), path: p, count: m.getChildCount(c) };
      if (depth > 1 && e.count) e.children = treeNodes(tree, c, p, depth - 1);
      out.push(e);
    }
    return out;
  }
  function selectedPaths(tree) {
    var sel = tree.getSelectionPaths(), out = [];
    if (!sel) return out;
    var m = tree.getModel();
    for (var i = 0; i < sel.length; i++) {
      var objs = sel[i].getPath(), p = [];
      for (var k = 1; k < objs.length; k++) p.push(m.getIndexOfChild(objs[k - 1], objs[k]));
      out.push(p);
    }
    return out;
  }
  engine.tree = { label: nodeLabel, nodeAt: nodeAt, pathOf: treePathOf, nodes: treeNodes, selected: selectedPaths };

  // ------------------------------------------------------------------ dialogs
  var mode = String(System.getProperty("ocm.engine.hidden")) === "1" ? "engine" : "classic";
  var placed = new java.util.WeakHashMap();      // dialog -> its on-screen bounds (to bring it back)

  function isOurs(w) { return w.getClass().getName().indexOf("jdk.nashorn") >= 0; }
  function openDialogs() {
    var frame = esysFrame();
    return windows().filter(function (w) {
      return w instanceof Awt.Dialog && w.isVisible() && w !== frame && !isOurs(w);
    });
  }
  function dialogId(w) { return String(System.identityHashCode(w)); }
  function describeDialog(w) {
    var texts = [], buttons = [], fields = [], progress = null;
    walk(w, function (c) {
      if (!c.isVisible()) return null;
      if (c instanceof Sw.JButton) { var bt = textOf(c); if (bt) buttons.push({ text: bt, enabled: c.isEnabled(), name: str(c.getName()) }); }
      else if (c instanceof Sw.JProgressBar) progress = { value: c.getValue(), max: c.getMaximum(), indeterminate: c.isIndeterminate(), text: str(c.getString()) };
      else if (c instanceof Sw.JTextField || c instanceof Sw.JPasswordField) fields.push({ name: str(c.getName()), text: c instanceof Sw.JPasswordField ? "" : textOf(c), secret: c instanceof Sw.JPasswordField });
      else if (c instanceof Sw.JLabel || c instanceof Sw.text.JTextComponent) {
        var t = textOf(c);
        if (t && t.trim()) texts.push(t.replace(/<br\s*\/?>/gi, "\n").replace(/<[^>]+>/g, "").trim());
      }
      return null;
    });
    var title = "";
    try { title = str(w.getTitle()) || ""; } catch (e) {}
    return { id: dialogId(w), title: title, text: texts.join("\n"), buttons: buttons, fields: fields, progress: progress,
             modal: w.isModal() };
  }
  // engine mode: new dialogs go off screen and shrink to a pixel (macOS keeps a strip of every window on screen; the
  // app shows them instead); they aren't hidden, that would close them unanswered. Classic mode: back as they were.
  function placeDialogs() {
    openDialogs().forEach(function (w) {
      if (mode === "engine") {
        if (!placed.containsKey(w)) { placed.put(w, w.getBounds()); w.setBounds(-20000, -20000, 1, 1); }
      } else if (placed.containsKey(w)) {
        w.setBounds(placed.remove(w));
        w.toFront();
      }
    });
  }

  // ------------------------------------------------------------------ generic ops
  engine.op("engine.info", function () {
    return { version: VERSION, esys: str(System.getProperty("ocm.esysVersion")), ops: Object.keys(ops).sort(), mode: mode };
  });

  // E-Sys's window in engine mode: hidden, but only while none of its dialogs is open (hiding a window closes its
  // open dialogs unanswered, which E-Sys doesn't survive at startup). Dialogs opened later show fine without it.
  // Until then it waits off screen (macOS keeps a thin strip of it at the edge).
  var frameHidden = false, frameAt = null;
  function placeFrame() {
    var f = esysFrame();
    if (!f) return;
    if (mode === "engine") {
      if (frameHidden || !f.isVisible()) return;
      if (!frameAt) { frameAt = f.getBounds(); f.setBounds(-30000, -30000, 200, 100); }
      if (openDialogs().length === 0) { f.setVisible(false); frameHidden = true; }
    } else if (frameAt) {
      f.setBounds(frameAt);
      frameAt = null;
      if (frameHidden) { frameHidden = false; f.setVisible(true); }
      f.setState(Awt.Frame.NORMAL);
      f.toFront();
    }
  }
  engine.op("ui.window", function (a) {
    if (a && a.mode) {
      mode = a.mode === "engine" ? "engine" : "classic";
      placeFrame();
      placeDialogs();
    }
    return { mode: mode };
  }, { ui: true });

  // E-Sys's modules as its navigation bar lists them: [{id, title, section, sectionTitle, enabled}]
  function outlookView() {
    var OV = cls("com.bmw.esys.gui.outlookbar.OutlookView");
    return walk(esysFrame(), function (c) { return OV && OV.isInstance(c) ? c : null; });
  }
  function buttonTitle(b) {
    var a = b.getAction(), t = a ? a.getValue(Sw.Action.NAME) : null;
    var title = str(t) || textOf(b) || str(b.getToolTipText()) || "";
    if (!title) {                       // E-Sys draws the module's name in the button's panel
      try {
        var panel = fieldOf(b, "viewButton");
        walk(panel, function (c) { var x = textOf(c); if (!title && c instanceof Sw.JLabel && x && x.trim()) title = x.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim(); return null; });
      } catch (e) {}
    }
    if (!title && a) { try { title = str(a.getValue(Sw.Action.SHORT_DESCRIPTION)) || ""; } catch (e) {} }
    return title;
  }
  function moduleButtons() {
    var ov = outlookView();
    if (!ov) throw "E-Sys's navigation bar isn't there yet";
    var bySection = new java.util.IdentityHashMap(), secs = fieldOf(ov, "sections");
    var it = secs.entrySet().iterator();
    while (it.hasNext()) {
      var e = it.next();
      walk(e.getValue(), function (c) { if (c instanceof Sw.JButton) bySection.put(c, String(e.getKey())); return null; });
    }
    var out = [], mb = fieldOf(ov, "moduleButton").entrySet().iterator();
    while (mb.hasNext()) {
      var m = mb.next(), b = m.getValue(), sec = bySection.get(b);
      var st = null;
      try { st = str(Java.type("com.bmw.esys.gui.Messages").getString(sec)); } catch (eM) {}
      if (st && /^<.*>$/.test(st)) st = null;
      out.push({ id: String(m.getKey()), title: buttonTitle(b), section: sec, sectionTitle: st || sec, enabled: b.isEnabled(), button: b });
    }
    return out;
  }
  engine.moduleButtons = moduleButtons;
  engine.op("ui.modules", function () {
    return moduleButtons().map(function (m) { return { id: m.id, title: m.title, section: m.section, sectionTitle: m.sectionTitle, enabled: m.enabled }; });
  }, { ui: true });

  // open an E-Sys module by id (as ui.modules lists it): clicks its navigation button like a user would
  engine.op("ui.open", function (a) {
    var m = moduleButtons().filter(function (x) { return x.id === a.id; })[0];
    if (!m) throw "E-Sys has no module " + a.id;
    if (!m.enabled) throw m.title + " is not available now";
    m.button.doClick();
    return true;
  }, { ui: true });

  engine.op("ui.module", function () {
    var inst = esysController();
    return { id: inst ? str(inst.getCurrentModule()) : null };
  }, { ui: true });

  engine.op("ui.get", function (a) {
    return (a.names || [a.name]).map(function (n) {
      try { return describe(findByName(n)); } catch (e) { return { name: n, missing: true }; }
    });
  }, { ui: true });

  engine.op("ui.click", function (a) {
    var c = findByName(a.name);
    if (!c.isEnabled()) throw a.name + " is not available now";
    if (c instanceof Sw.AbstractButton) c.doClick();
    else throw a.name + " is not a button";
    return true;
  }, { ui: true });

  engine.op("ui.setText", function (a) {
    var c = findByName(a.name);
    if (!(c instanceof Sw.text.JTextComponent)) throw a.name + " is not a text field";
    c.setText(a.text || "");
    return true;
  }, { ui: true });

  engine.op("ui.select", function (a) {
    var c = findByName(a.name);
    if (c instanceof Sw.JComboBox) {
      for (var i = 0; i < c.getItemCount(); i++) if (String(c.getItemAt(i)) === a.item) { c.setSelectedIndex(i); return true; }
      throw a.item + " is not in " + a.name;
    }
    if (c instanceof Sw.AbstractButton) { if (c.isSelected() !== !!a.on) c.doClick(); return true; }
    throw a.name + " can't be selected";
  }, { ui: true });

  // tree by automation name: {name, path: [i, j, ...], depth} -> {root, nodes, selected}
  engine.op("ui.tree", function (a) {
    var t = findByName(a.name);
    if (!(t instanceof Sw.JTree)) throw a.name + " is not a tree";
    if (!t.getModel() || !t.getModel().getRoot()) return { root: null, nodes: [], selected: [] };
    var node = nodeAt(t, a.path || []);
    return { root: a.path && a.path.length ? nodeLabel(t, node) : nodeLabel(t, t.getModel().getRoot()),
             nodes: treeNodes(t, node, a.path || [], Math.max(1, Math.min(a.depth || 1, 6))), selected: selectedPaths(t) };
  }, { ui: true });

  engine.op("ui.treeSelect", function (a) {
    var t = findByName(a.name);
    var paths = (a.paths || []).map(function (p) { return treePathOf(t, p); });
    t.setSelectionPaths(Java.to(paths, "javax.swing.tree.TreePath[]"));
    if (paths.length) t.scrollPathToVisible(paths[0]);
    return selectedPaths(t);
  }, { ui: true });

  engine.op("ui.dialogs", function () { return openDialogs().map(describeDialog); }, { ui: true });

  // answer a dialog: {id, button, fields: {name: text}}
  engine.op("ui.answer", function (a) {
    var w = openDialogs().filter(function (d) { return dialogId(d) === String(a.id); })[0];
    if (!w) throw "that dialog is closed";
    if (a.fields) Object.keys(a.fields).forEach(function (n) {
      walk(w, function (c) { if (c instanceof Sw.JTextField && String(c.getName()) === n) { c.setText(a.fields[n]); return c; } return null; });
    });
    var b = walk(w, function (c) { return c instanceof Sw.JButton && textOf(c) === a.button ? c : null; });
    if (!b) throw "the dialog has no button " + a.button;
    b.doClick();
    return true;
  }, { ui: true });

  // ------------------------------------------------------------------ state
  function state() {
    var f = esysFrame(), inst = esysController(), connected = false, conn = null;
    try { connected = !!Java.type("com.bmw.esys.domain.psdz.PsdzConnection").isConnected(); } catch (e) {}
    try {
      var lc = Java.type("com.bmw.esys.domain.control.ConnectionLogic").getInstance().getLastConnection();
      if (lc) conn = { project: str(lc.getProject()), vehicleInfo: str(lc.getVehicleinfo()), url: str(lc.getUrl()),
                       type: str(lc.getConnectionType()), series: str(lc.getSeries()), iStep: str(lc.getIStepShipment()) };
    } catch (e) {}
    var status = [];
    try {
      walk(f.getStatusbar(), function (c) { var t = textOf(c); if (c instanceof Sw.JLabel && t && t.trim()) status.push(t.replace(/<[^>]+>/g, "").trim()); return null; });
    } catch (e) {}
    return { ready: !!f, mode: mode, module: inst ? str(inst.getCurrentModule()) : null, connected: connected,
             connection: conn, status: status, dialogs: openDialogs().map(describeDialog) };
  }

  // ------------------------------------------------------------------ http
  var token = java.util.UUID.randomUUID().toString().replace(/-/g, "");
  function send(ex, code, obj) {
    var body = new java.lang.String(JSON.stringify(obj)).getBytes("UTF-8");
    ex.getResponseHeaders().set("Content-Type", "application/json; charset=utf-8");
    ex.sendResponseHeaders(code, body.length);
    var os = ex.getResponseBody();
    os.write(body);
    os.close();
  }
  function readBody(ex) {
    var s = new java.util.Scanner(ex.getRequestBody(), "UTF-8").useDelimiter("\\A");
    return s.hasNext() ? String(s.next()) : "";
  }
  function toJs(v) {   // Java values in results become plain JSON
    if (v === null || v === undefined) return null;
    if (v instanceof java.lang.String) return String(v);
    if (v instanceof java.lang.Number) return Number(v);
    if (v instanceof java.lang.Boolean) return !!v;
    return v;
  }

  var server = null;
  function start() {
    var HttpServer = Java.type("com.sun.net.httpserver.HttpServer");
    server = HttpServer.create(new java.net.InetSocketAddress(java.net.InetAddress.getLoopbackAddress(), 0), 0);
    server.setExecutor(java.util.concurrent.Executors.newFixedThreadPool(4));
    server.createContext("/v1/", function (ex) {
      try {
        if (String(ex.getRequestHeaders().getFirst("X-OpenLauncher-Token")) !== token) { send(ex, 403, { ok: false, error: "bad token" }); return; }
        var p = String(ex.getRequestURI().getPath());
        if (p === "/v1/state") { send(ex, 200, { ok: true, result: onEdt(function () { placeDialogs(); return state(); }) }); return; }
        if (p !== "/v1/call") { send(ex, 404, { ok: false, error: "no such path" }); return; }
        var req = JSON.parse(readBody(ex) || "{}");
        var op = ops[req.op];
        if (!op) { send(ex, 200, { ok: false, error: "unknown op " + req.op }); return; }
        var res = op.ui ? onEdt(function () { return op.fn(req.args || {}); }) : op.fn(req.args || {});
        send(ex, 200, { ok: true, result: toJs(res) });
      } catch (e) {
        var msg = String(e && e.getMessage ? e.getMessage() : e);
        try { send(ex, 200, { ok: false, error: msg }); } catch (e2) {}
      }
    });
    server.start();
    var port = server.getAddress().getPort();
    var f = System.getProperty("ocm.engineFile");
    if (f) {
      var tmp = new File(String(f) + ".tmp");
      var w = new java.io.OutputStreamWriter(new java.io.FileOutputStream(tmp), "UTF-8");
      w.write(JSON.stringify({ port: port, token: token, pid: java.lang.ProcessHandle.current().pid(), esys: str(System.getProperty("ocm.esysVersion")), version: VERSION }));
      w.close();
      try { java.nio.file.Files.setPosixFilePermissions(tmp.toPath(), java.nio.file.attribute.PosixFilePermissions.fromString("rw-------")); } catch (eP) {}
      java.nio.file.Files.move(tmp.toPath(), new File(String(f)).toPath(), java.nio.file.StandardCopyOption.REPLACE_EXISTING);
      new File(String(f)).deleteOnExit();
    }
    log("Engine bridge listening on 127.0.0.1:" + port + " (" + Object.keys(ops).length + " ops, " + mode + " mode)");
  }

  // modules: esys/engine/*.js
  var dir = new File(new File(String(System.getProperty("ocm.agent"))).getParentFile(), "engine");
  var files = dir.listFiles();
  if (files) {
    java.util.Arrays.sort(files);
    for (var i = 0; i < files.length; i++) {
      if (!/\.js$/.test(String(files[i].getName()))) continue;
      try { load(files[i].getPath())(engine); }
      catch (eM) { log("Engine module " + files[i].getName() + " not loaded: " + eM); }
    }
  }

  // place windows the moment they open, not at the next tick (no flash of E-Sys's window or its dialogs)
  var windowListener = new java.awt.event.AWTEventListener(function (ev) {
    if (mode !== "engine" || ev.getID() !== java.awt.event.WindowEvent.WINDOW_OPENED) return;
    try { placeFrame(); placeDialogs(); } catch (eW) {}
  });
  try {
    Awt.Toolkit.getDefaultToolkit().addAWTEventListener(windowListener, Awt.AWTEvent.WINDOW_EVENT_MASK);
  } catch (eL) { log("Engine: no window listener: " + eL); }

  // engine mode: E-Sys's window and dialogs stay off screen
  function tick() {
    if (server === null) { try { start(); } catch (eS) { log("Engine bridge could not start: " + eS); server = false; } }
    try { placeFrame(); placeDialogs(); } catch (eD) {}
  }

  return { tick: tick, stop: function () {
    if (server) server.stop(0);
    try { Awt.Toolkit.getDefaultToolkit().removeAWTEventListener(windowListener); } catch (e) {}
  } };
});
