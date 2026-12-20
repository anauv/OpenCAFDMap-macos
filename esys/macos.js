// OpenLauncher for macOS: fixes for running E-Sys (a Windows Swing program) on a Mac. Loaded by esys/bootstrap.js
// before E-Sys's main class, only in E-Sys started by OpenLauncher. Nothing in E-Sys is changed.
//
// Right-click menus: E-Sys opens its context menus (CAFD/ECU trees, tables) in mouseReleased when
// MouseEvent.isPopupTrigger() is true. On Windows the release of the right button is the popup trigger; on macOS
// Java sets it on the press only, so E-Sys never shows its menus. An EventQueue in front of AWT's marks the release
// of a right click (or a Control-click) as the popup trigger as well, the way Windows does.
(function () {
  var System = java.lang.System;
  if (String(System.getProperty("os.name")).indexOf("Mac") !== 0) return;
  var ME = java.awt.event.MouseEvent, IE = java.awt.event.InputEvent;

  function note(msg) {
    try {
      var w = new java.io.FileWriter(String(System.getProperty("ocm.log")), true);
      w.write("[" + new java.text.SimpleDateFormat("yyyy-MM-dd HH:mm:ss.SSS").format(new java.util.Date()) + "] "
              + msg + "\r\n");
      w.close();
    } catch (e) {}
  }

  function popupRelease(e) {
    if (!(e instanceof ME) || e.getID() !== ME.MOUSE_RELEASED || e.isPopupTrigger()) return null;
    var ctrlClick = e.getButton() === ME.BUTTON1 && (e.getModifiersEx() & IE.CTRL_DOWN_MASK) !== 0;
    if (e.getButton() !== ME.BUTTON3 && !ctrlClick) return null;
    return new ME(e.getComponent(), e.getID(), e.getWhen(), e.getModifiers(), e.getX(), e.getY(),
                  e.getXOnScreen(), e.getYOnScreen(), e.getClickCount(), true, e.getButton());
  }

  try {
    var Queue = Java.extend(java.awt.EventQueue);
    var q = new Queue() {
      dispatchEvent: function (e) {
        var fixed = null;
        try { fixed = popupRelease(e); } catch (x) {}
        Java.super(q).dispatchEvent(fixed || e);
      }
    };
    java.awt.Toolkit.getDefaultToolkit().getSystemEventQueue().push(q);
    note("macOS: right-click menus enabled (popup trigger on release, as on Windows)");
  } catch (e) {
    note("macOS: right-click fix not active: " + e);
  }
})();
