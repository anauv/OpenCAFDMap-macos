// swift-tools-version:5.10
// OpenLauncher's window (SwiftUI). macos/build_app.sh builds it and puts it in OpenLauncher.app; the work behind it
// (lists, import, starting E-Sys, labels) is done by ocm/backend.py with the app's bundled Python.
import PackageDescription

let package = Package(
    name: "OpenLauncher",
    platforms: [.macOS(.v14)],
    targets: [
        .executableTarget(name: "OpenLauncher", path: "Sources/OpenLauncher")
    ]
)
