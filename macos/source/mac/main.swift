// The Mac window. It starts the bundled engine and shows its page in a WebKit view.
import AppKit
import WebKit

final class App: NSObject, NSApplicationDelegate, NSWindowDelegate, WKScriptMessageHandler, WKNavigationDelegate {
    let name = "Chat Backup for iPhone"
    var window: NSWindow!, web: WKWebView!
    let engine = Process(), input = Pipe(), output = Pipe()
    var base: URL?, closing = false

    func applicationDidFinishLaunching(_ n: Notification) {
        makeMenu()
        let c = WKWebViewConfiguration()
        c.userContentController.add(self, name: "folder")
        c.websiteDataStore = .nonPersistent()
        web = WKWebView(frame: .zero, configuration: c)
        web.navigationDelegate = self
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 920, height: 720),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = name
        window.appearance = NSAppearance(named: .aqua)
        window.backgroundColor = .white
        window.contentMinSize = NSSize(width: 560, height: 560)
        window.contentView = web
        window.delegate = self
        window.center()
        window.setFrameAutosaveName("main")
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        start()
    }

    func start() {
        engine.executableURL = Bundle.main.bundleURL.appendingPathComponent("Contents/Resources/engine/engine")
        engine.standardInput = input       // the engine ends when this closes, even after a crash here
        engine.standardOutput = output
        engine.terminationHandler = { _ in DispatchQueue.main.async { if !self.closing { self.fail("Its engine stopped.") } } }
        output.fileHandleForReading.readabilityHandler = { h in
            let line = String(data: h.availableData, encoding: .utf8)?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
            h.readabilityHandler = nil
            DispatchQueue.main.async {
                guard let u = URL(string: line), u.host == "127.0.0.1" else { return }
                self.base = u
                self.web.load(URLRequest(url: u))
            }
        }
        #if SNAPSHOT  // test builds only: save a picture of the page, then quit
        DispatchQueue.main.asyncAfter(deadline: .now() + 12) {
            self.web.takeSnapshot(with: nil) { i, e in
                if let e { print(e) }
                try? i?.tiffRepresentation?.write(to: URL(fileURLWithPath: ProcessInfo.processInfo.environment["SNAPSHOT"]!))
                NSApp.terminate(nil)
            }
        }
        #endif
        do { try engine.run() } catch { fail(error.localizedDescription) }
    }

    func fail(_ why: String) {
        closing = true
        let a = NSAlert()
        a.messageText = "\(name) has to close"
        a.informativeText = "\(why) Open the app again. If this keeps happening, install it again."
        a.runModal()
        NSApp.terminate(nil)
    }

    // Choose button
    func userContentController(_ c: WKUserContentController, didReceive m: WKScriptMessage) {
        let p = NSOpenPanel()
        p.canChooseDirectories = true; p.canChooseFiles = false; p.canCreateDirectories = true
        p.prompt = "Choose"; p.message = "Choose a folder or an external drive for your backups"
        p.directoryURL = URL(fileURLWithPath: "/Volumes")
        p.beginSheetModal(for: window) { r in
            guard r == .OK, let path = p.url?.path else { return }
            self.web.callAsyncJavaScript("window.folderChosen(path)", arguments: ["path": path], in: nil, in: .page)
        }
    }

    // Stay on the app's own page.
    func webView(_ w: WKWebView, decidePolicyFor a: WKNavigationAction, decisionHandler d: @escaping (WKNavigationActionPolicy) -> Void) {
        let u = a.request.url
        d(u?.host == base?.host && u?.port == base?.port ? .allow : .cancel)
    }

    // Closing the window during a task would cut a backup or restore short, so ask first.
    func windowShouldClose(_ w: NSWindow) -> Bool { NSApp.terminate(nil); return false }
    func applicationShouldTerminate(_ s: NSApplication) -> NSApplication.TerminateReply {
        if closing || !engine.isRunning || base == nil { return .terminateNow }
        web.evaluateJavaScript("S && S.job && S.job.state === 'running'") { v, _ in
            var ok = true
            if v as? Bool == true {
                let a = NSAlert()
                a.messageText = "A task is still running"
                a.informativeText = "Closing the app stops it. If a restore is running, some chats may be missing on the iPhone until you restore again."
                a.addButton(withTitle: "Keep Running"); a.addButton(withTitle: "Stop and Close")
                ok = a.runModal() == .alertSecondButtonReturn
            }
            if ok { self.closing = true; try? self.input.fileHandleForWriting.close(); self.engine.waitUntilExit() }
            s.reply(toApplicationShouldTerminate: ok)
        }
        return .terminateLater
    }

    @objc func about() { web.evaluateJavaScript("window.showAbout()", completionHandler: nil) }

    func makeMenu() {
        let bar = NSMenu()
        func add(_ title: String, _ items: [(String, Selector, String)]) {
            let m = NSMenu(title: title), i = NSMenuItem()
            for (t, s, k) in items { m.addItem(withTitle: t, action: s, keyEquivalent: k) }
            i.submenu = m; bar.addItem(i)
        }
        add(name, [("About \(name)", #selector(about), ""),
                   ("Hide \(name)", #selector(NSApplication.hide(_:)), "h"), ("Quit \(name)", #selector(NSApplication.terminate(_:)), "q")])
        add("Edit", [("Cut", #selector(NSText.cut(_:)), "x"), ("Copy", #selector(NSText.copy(_:)), "c"),
                     ("Paste", #selector(NSText.paste(_:)), "v"), ("Select All", #selector(NSText.selectAll(_:)), "a")])
        add("Window", [("Minimize", #selector(NSWindow.performMiniaturize(_:)), "m"), ("Close", #selector(NSWindow.performClose(_:)), "w")])
        NSApp.mainMenu = bar
    }
}

let app = NSApplication.shared, delegate = App()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
