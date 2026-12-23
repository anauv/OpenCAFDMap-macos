// E-Sys 3.30 to 26: the parts of E-Sys that our scripts use, under the name each version has for them.
//
//   window and modules   26 calls EsysController guicontroller.EsysGUIController; its getters came with 22.x, the fields
//                        behind them (instance, cacheModules, currentModule) are the same in every version
//   bars                 fields of EsysFrame (3.x), Menubar / Toolbar / Statusbar (22-24), ...View / StatusBarPanel (25.10, 26)
//   coding tree          coding.FDLTreeNode (3.30-3.36), fdl.Fdl1TreeNode (3.38-25), fdl.model.Fdl1TreeNode (26)
//   JAXB                 its own first version (3.30-3.36, domain.base.*), javax.xml.bind (3.38-25), jakarta.xml.bind (26)
//   PsdZ                 one class Psdz (until 3.38), PsdzConfiguration + PsdzLogic (from 3.39)
// Loaded by each script that needs it; nothing here runs before it's asked for (E-Sys isn't up yet when the scripts load).
(function () {
  var GUI = "com.bmw.esys.gui.", DOM = "com.bmw.esys.domain.";
  function cls(name) {
    try { return java.lang.Class.forName(name, false, java.lang.Thread.currentThread().getContextClassLoader()); }
    catch (e) { return null; }
  }
  function first() {
    for (var i = 0; i < arguments.length; i++) { var c = cls(arguments[i]); if (c) return c; }
    return null;
  }
  function get(obj, clazz, name) {
    for (var c = clazz; c; c = c.getSuperclass()) {
      try { var f = c.getDeclaredField(name); f.setAccessible(true); return f.get(obj); } catch (e) {}
    }
    return null;
  }
  var ctl = first(GUI + "control.EsysController", GUI + "control.guicontroller.EsysGUIController");

  function controller() { return ctl ? get(null, ctl, "instance") : null; }
  function part(name) { var i = controller(); return i ? get(i, ctl, name) : null; }
  function modules() { return part("cacheModules"); }                       // module name -> its controller, once opened
  function currentModule() { return String(part("currentModule")); }
  function openModule(id, section) { Java.type(ctl.getName()).openModule(id, section, new java.util.HashMap()); }
  function frame() {
    var fs = java.awt.Frame.getFrames();
    for (var i = 0; i < fs.length; i++) if (String(fs[i].getClass().getName()) === GUI + "control.EsysFrame") return fs[i];
    return null;
  }
  // "menu", "tool" or "status": is this one of the window's own bars?
  var BARS = { menu: /^(Menubar|MenubarView)$/, tool: /^(Toolbar|ToolbarView|EsysFrame\$MyToolBar)$/, status: /^(Statusbar|StatusBarPanel)$/ };
  function isBar(c, which) {
    var n = String(c.getClass().getName());
    if (n.indexOf(GUI + "control.") === 0) return BARS[which].test(n.substring(n.lastIndexOf(".") + 1));
    if (which !== "status" || n !== "javax.swing.JPanel") return false;
    var f = frame();                                                        // 3.x: a plain panel
    return !!f && get(f, f.getClass(), "statusbar") === c;
  }

  // The value list below "Ausgelesen", made again after its names have changed
  var nodes = first(GUI + "fdl.model.Fdl1TreeNode", GUI + "fdl.Fdl1TreeNode", GUI + "coding.FDLTreeNode");
  function renewValues(node) {
    var N = Java.type(nodes.getName());
    if (typeof N.setInterpretationSelectionList === "function") N.setInterpretationSelectionList(node);
    else node.getUserObject().getFormat().setPossibleValues(N.findPossibleValues(node.getParent().getParent().getUserObject()));   // 3.30, 3.31
  }

  // The JAXB an E-Sys class was made for: { Context, Element }
  function jaxb(clazz) {
    var own = Java.from(clazz.getAnnotations()).some(function (a) {
      return String(a.annotationType().getName()).indexOf("jakarta.") === 0;
    });
    var p = (own ? "jakarta" : "javax") + ".xml.bind.JAXB";
    return { Context: Java.type(p + "Context"), Element: Java.type(p + "Element") };
  }

  // PsdZ: psdzRoot() is the folder with psdzdata in it, psdzLogic() decrypts CAFDs and calculates with vehicle orders
  function psdzLogic() {
    var old = cls(DOM + "psdz.Psdz") ? Java.type(DOM + "psdz.Psdz") : null;
    return old && typeof old.getInstance === "function" ? old.getInstance() : Java.type(DOM + "psdz.PsdzLogic").getInstance();
  }
  function psdzOwner() {                                                    // the object that knows the folder
    var l = psdzLogic();
    return /\.Psdz$/.test(String(l.getClass().getName())) ? l : Java.type(DOM + "psdz.PsdzConfiguration").getInstance();
  }
  function psdzRoot() {
    var o = psdzOwner(), m = o.getClass().getDeclaredMethod("getRoot");     // static in 3.31, not public until 3.36
    m.setAccessible(true);
    return m.invoke(o);
  }
  function psdzStart() {                                                    // without E-Sys's window, which does this itself
    var o = psdzOwner();
    try { o.getClass().getMethod("setPsdzRoot"); } catch (e) { return; }    // 3.30, 3.31: done when it was made
    o.setPsdzRoot();
  }

  return {
    cls: cls, get: get, controller: controller, part: part, modules: modules, currentModule: currentModule,
    openModule: openModule, frame: frame, isBar: isBar, renewValues: renewValues, jaxb: jaxb,
    psdzRoot: psdzRoot, psdzLogic: psdzLogic, psdzStart: psdzStart, controllerClass: ctl
  };
})();
