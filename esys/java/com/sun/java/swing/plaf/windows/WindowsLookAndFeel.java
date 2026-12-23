package com.sun.java.swing.plaf.windows;

import javax.swing.LookAndFeel;
import javax.swing.UIDefaults;
import javax.swing.UIManager;
import javax.swing.UnsupportedLookAndFeelException;

/**
 * E-Sys 3.30-3.38 always asks for the Windows look when it starts, and stops when Java doesn't have it. This one is
 * there, and puts back the look that was in use: OpenLauncher's (esys/macos.js), or Java's own for the Mac.
 */
public class WindowsLookAndFeel extends LookAndFeel {
    private final LookAndFeel own = UIManager.getLookAndFeel();

    @Override public void initialize() {
        try {
            UIManager.setLookAndFeel(own);
        } catch (UnsupportedLookAndFeelException e) {
            throw new IllegalStateException(e);
        }
    }

    @Override public UIDefaults getDefaults() { return UIManager.getLookAndFeelDefaults(); }
    @Override public String getName() { return "Windows"; }
    @Override public String getID() { return "Windows"; }
    @Override public String getDescription() { return "Stands in for the Windows look on a Mac"; }
    @Override public boolean isNativeLookAndFeel() { return false; }
    @Override public boolean isSupportedLookAndFeel() { return true; }
}
