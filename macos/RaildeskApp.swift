import AppKit
import Foundation
import UniformTypeIdentifiers
import WebKit

// Exact ISO A3 dimensions in PostScript points (72 pt / 25.4 mm)
private let A3_LONG_PT: CGFloat = 420.0 * 72.0 / 25.4   // 1190.5512 pt
private let A3_SHORT_PT: CGFloat = 297.0 * 72.0 / 25.4  // 841.8898 pt

// MARK: - Embedded Web Bundle URL Scheme (raildesk://app/...)

final class BundleSchemeHandler: NSObject, WKURLSchemeHandler {
    let webRoot: URL
    var localProjectData: Data?

    init(webRoot: URL, localProjectData: Data? = nil) {
        self.webRoot = webRoot
        self.localProjectData = localProjectData
    }

    private func mimeType(for ext: String) -> String {
        switch ext.lowercased() {
        case "html": return "text/html; charset=utf-8"
        case "css": return "text/css; charset=utf-8"
        case "js": return "application/javascript; charset=utf-8"
        case "json": return "application/json; charset=utf-8"
        case "svg": return "image/svg+xml"
        case "png": return "image/png"
        case "woff2": return "font/woff2"
        case "ttf": return "font/ttf"
        default: return "application/octet-stream"
        }
    }

    func webView(_ webView: WKWebView, start urlSchemeTask: WKURLSchemeTask) {
        guard let url = urlSchemeTask.request.url else {
            urlSchemeTask.didFailWithError(URLError(.badURL))
            return
        }

        var relPath = url.path
        if relPath.isEmpty || relPath == "/" {
            relPath = "/index.html"
        }

        if relPath == "/local-project.json", let data = localProjectData {
            let response = HTTPURLResponse(
                url: url,
                statusCode: 200,
                httpVersion: "HTTP/1.1",
                headerFields: [
                    "Content-Type": "application/json; charset=utf-8",
                    "Content-Length": "\(data.count)",
                    "Cache-Control": "no-store",
                ]
            )!
            urlSchemeTask.didReceive(response)
            urlSchemeTask.didReceive(data)
            urlSchemeTask.didFinish()
            return
        }

        let trimmed = relPath.trimmingCharacters(in: CharacterSet(charactersIn: "/"))
        let fileURL = webRoot.appendingPathComponent(trimmed).standardizedFileURL

        // Prevent path traversal outside webRoot
        guard fileURL.path.hasPrefix(webRoot.standardizedFileURL.path),
              let data = try? Data(contentsOf: fileURL)
        else {
            let resp = HTTPURLResponse(url: url, statusCode: 404, httpVersion: "HTTP/1.1", headerFields: nil)!
            urlSchemeTask.didReceive(resp)
            urlSchemeTask.didFinish()
            return
        }

        let mime = mimeType(for: fileURL.pathExtension)
        let response = HTTPURLResponse(
            url: url,
            statusCode: 200,
            httpVersion: "HTTP/1.1",
            headerFields: [
                "Content-Type": mime,
                "Content-Length": "\(data.count)",
                "Cache-Control": "no-cache",
            ]
        )!
        urlSchemeTask.didReceive(response)
        urlSchemeTask.didReceive(data)
        urlSchemeTask.didFinish()
    }

    func webView(_ webView: WKWebView, stop urlSchemeTask: WKURLSchemeTask) {}
}

// MARK: - Dedicated Offscreen Vector A3 PDF Serializer

final class VectorPDFExporter: NSObject, WKNavigationDelegate {
    private var printWebView: WKWebView?
    private var completion: ((Result<Data, Error>) -> Void)?
    private var pageWidthPt: CGFloat = A3_LONG_PT
    private var pageHeightPt: CGFloat = A3_SHORT_PT

    private static func svgViewBoxSize(_ svgMarkup: String) -> (Double, Double)? {
        guard let range = svgMarkup.range(of: #"viewBox="[^"]+""#, options: .regularExpression) else {
            return nil
        }
        let attr = svgMarkup[range]
        let nums = attr
            .replacingOccurrences(of: "viewBox=\"", with: "")
            .replacingOccurrences(of: "\"", with: "")
            .split(whereSeparator: { $0 == " " || $0 == "," })
            .compactMap { Double($0) }
        guard nums.count == 4, nums[2] > 0, nums[3] > 0 else { return nil }
        return (nums[2], nums[3])
    }

    func renderSVGToA3PDF(svgMarkup: String, completion: @escaping (Result<Data, Error>) -> Void) {
        self.completion = completion
        let mmToPt: Double = 72.0 / 25.4
        let pageWMm: Double
        let pageHMm: Double
        if let (w, h) = Self.svgViewBoxSize(svgMarkup) {
            if h > w {
                pageWMm = 297.0
                pageHMm = min(420.0, max(297.0, 297.0 * (h / w)))
            } else {
                pageHMm = 297.0
                pageWMm = min(420.0, max(297.0, 297.0 * (w / h)))
            }
        } else {
            pageWMm = 420.0
            pageHMm = 297.0
        }
        self.pageWidthPt = CGFloat(pageWMm * mmToPt)
        self.pageHeightPt = CGFloat(pageHMm * mmToPt)
        let pageSizeCSS = String(format: "%.2fmm %.2fmm", pageWMm, pageHMm)

        let config = WKWebViewConfiguration()
        let rect = CGRect(x: 0, y: 0, width: pageWidthPt, height: pageHeightPt)
        let wv = WKWebView(frame: rect, configuration: config)
        wv.navigationDelegate = self
        self.printWebView = wv

        // Note: In WebKit, 1 AppKit/PDF point == 1 CSS px (whereas CSS `pt` is 4/3 CSS px).
        // Using `px` ensures exact 1:1 mapping into WKPDFConfiguration's A3 point rect.
        let html = """
        <!doctype html>
        <html>
        <head>
        <meta charset="utf-8">
        <style>
          @page { size: \(pageSizeCSS); margin: 0; }
          html, body {
            margin: 0;
            padding: 0;
            width: \(pageWidthPt)px;
            height: \(pageHeightPt)px;
            overflow: hidden;
            background: #ffffff;
          }
          .sheet {
            width: \(pageWidthPt)px;
            height: \(pageHeightPt)px;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 10px;
            box-sizing: border-box;
          }
          svg {
            width: 100%;
            height: 100%;
            display: block;
          }
        </style>
        </head>
        <body><div class="sheet">\(svgMarkup)</div></body>
        </html>
        """
        wv.loadHTMLString(html, baseURL: nil)
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        // Wait briefly for CoreText font layout before serializing vector PDF
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.08) { [weak self] in
            guard let self = self else { return }
            let pdfConfig = WKPDFConfiguration()
            pdfConfig.rect = CGRect(x: 0, y: 0, width: self.pageWidthPt, height: self.pageHeightPt)
            webView.createPDF(configuration: pdfConfig) { result in
                let cb = self.completion
                self.completion = nil
                self.printWebView = nil
                cb?(result)
            }
        }
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        let cb = self.completion
        self.completion = nil
        self.printWebView = nil
        cb?(.failure(error))
    }
}

// MARK: - Headless CLI Renderer (--render input.json output.pdf|.svg [--no-proposals] [--no-water])

final class HeadlessRenderer: NSObject, WKNavigationDelegate {
    let webRoot: URL
    let projectURL: URL
    let outputURL: URL
    let noProposals: Bool
    let noWater: Bool

    private var webView: WKWebView!
    private var pdfExporter: VectorPDFExporter?

    init(webRoot: URL, projectURL: URL, outputURL: URL, noProposals: Bool, noWater: Bool) {
        self.webRoot = webRoot
        self.projectURL = projectURL
        self.outputURL = outputURL
        self.noProposals = noProposals
        self.noWater = noWater
    }

    func start() {
        guard let projectData = try? Data(contentsOf: projectURL) else {
            fputs("Error: Could not read input project \(projectURL.path)\n", stderr)
            exit(1)
        }

        let config = WKWebViewConfiguration()
        let handler = BundleSchemeHandler(webRoot: webRoot, localProjectData: projectData)
        config.setURLSchemeHandler(handler, forURLScheme: "raildesk")

        webView = WKWebView(frame: CGRect(x: 0, y: 0, width: 1440, height: 1020), configuration: config)
        webView.navigationDelegate = self
        webView.load(URLRequest(url: URL(string: "raildesk://app/index.html?project=local")!))
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        // Note: callAsyncJavaScript treats its string argument as the body of an async function,
        // so top-level `await` and `return` must be used directly (not an unreturned IIFE).
        let jsBody = """
        await window.ready;
        if (\(noProposals ? "true" : "false")) {
          document.getElementById('proposed').checked = false;
        }
        if (\(noWater ? "true" : "false")) {
          document.getElementById('waterToggle').checked = false;
        }
        return window.railAPI.exportSVGString();
        """

        webView.callAsyncJavaScript(jsBody, arguments: [:], in: nil, in: .page) { [weak self] result in
            guard let self = self else { return }
            switch result {
            case .failure(let err):
                fputs("Headless JS error: \(err.localizedDescription)\n", stderr)
                exit(1)
            case .success(let val):
                guard let svg = val as? String else {
                    fputs("Headless error: exportSVGString did not return SVG text.\n", stderr)
                    exit(1)
                }
                self.writeOutput(svg: svg)
            }
        }
    }

    private func writeOutput(svg: String) {
        let dir = outputURL.deletingLastPathComponent()
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)

        if outputURL.pathExtension.lowercased() == "svg" {
            do {
                try svg.write(to: outputURL, atomically: true, encoding: .utf8)
                exit(0)
            } catch {
                fputs("Failed writing SVG: \(error.localizedDescription)\n", stderr)
                exit(1)
            }
        } else {
            let exporter = VectorPDFExporter()
            self.pdfExporter = exporter
            exporter.renderSVGToA3PDF(svgMarkup: svg) { [weak self] res in
                guard let self = self else { return }
                switch res {
                case .failure(let err):
                    fputs("Failed creating vector PDF: \(err.localizedDescription)\n", stderr)
                    exit(1)
                case .success(let data):
                    do {
                        try data.write(to: self.outputURL, options: .atomic)
                        exit(0)
                    } catch {
                        fputs("Failed writing PDF: \(error.localizedDescription)\n", stderr)
                        exit(1)
                    }
                }
            }
        }
    }
}

// MARK: - Interactive Desktop Application Delegate

final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate, WKScriptMessageHandler, WKNavigationDelegate {
    let webRoot: URL
    var window: NSWindow!
    var webView: WKWebView!
    var currentFileURL: URL?
    var isDocumentDirty = false
    var pendingOpenURL: URL?
    var pageLoaded = false
    private var pdfExporter: VectorPDFExporter?

    init(webRoot: URL, initialFile: URL? = nil) {
        self.webRoot = webRoot
        self.pendingOpenURL = initialFile
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        setupMainMenu()

        let config = WKWebViewConfiguration()
        config.setURLSchemeHandler(BundleSchemeHandler(webRoot: webRoot), forURLScheme: "raildesk")
        config.userContentController.add(self, name: "raildesk")

        window = NSWindow(
            contentRect: NSRect(x: 0, y: 0, width: 1380, height: 900),
            styleMask: [.titled, .closable, .miniaturizable, .resizable],
            backing: .buffered,
            defer: false
        )
        window.minSize = NSSize(width: 900, height: 600)
        window.title = "Raildesk"
        window.center()
        window.setFrameAutosaveName("RaildeskMainWindow")
        window.delegate = self

        webView = WKWebView(frame: window.contentView!.bounds, configuration: config)
        webView.autoresizingMask = [.width, .height]
        webView.navigationDelegate = self
        window.contentView?.addSubview(webView)

        webView.load(URLRequest(url: URL(string: "raildesk://app/index.html")!))
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        return true
    }

    func application(_ sender: NSApplication, openFile filename: String) -> Bool {
        let url = URL(fileURLWithPath: filename)
        if pageLoaded {
            openProjectFile(at: url)
        } else {
            pendingOpenURL = url
        }
        return true
    }

    func windowShouldClose(_ sender: NSWindow) -> Bool {
        guard isDocumentDirty else { return true }
        let alert = NSAlert()
        alert.messageText = "Do you want to keep working or discard unsaved map edits?"
        alert.informativeText = "Your schematic changes have not been saved to a JSON project file yet."
        alert.alertStyle = .warning
        alert.addButton(withTitle: "Save Project…")
        alert.addButton(withTitle: "Discard Changes")
        alert.addButton(withTitle: "Cancel")

        let response = alert.runModal()
        if response == .alertFirstButtonReturn {
            sendMenuAction("save")
            return false
        } else if response == .alertSecondButtonReturn {
            isDocumentDirty = false
            return true
        }
        return false
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        pageLoaded = true
        if let pending = pendingOpenURL {
            pendingOpenURL = nil
            openProjectFile(at: pending)
        }
    }

    // MARK: JS -> Native Message Bridge

    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
        guard let body = message.body as? [String: Any],
              let action = body["action"] as? String
        else { return }

        switch action {
        case "setDirty":
            let dirty = (body["dirty"] as? Bool) ?? false
            let title = (body["title"] as? String) ?? "Raildesk"
            isDocumentDirty = dirty
            window.isDocumentEdited = dirty
            if let fileURL = currentFileURL {
                window.title = "\(title) — \(fileURL.lastPathComponent)"
                window.representedURL = fileURL
            } else {
                window.title = "Raildesk — \(title)"
                window.representedURL = nil
            }

        case "openJSON":
            promptOpenJSON()

        case "saveJSON":
            let filename = (body["filename"] as? String) ?? "network.json"
            let content = (body["content"] as? String) ?? ""
            saveTextFile(content: content, defaultName: filename, allowedExt: "json", reuseCurrentURL: true)

        case "saveJSONAs":
            let filename = (body["filename"] as? String) ?? "network.json"
            let content = (body["content"] as? String) ?? ""
            saveTextFile(content: content, defaultName: filename, allowedExt: "json", reuseCurrentURL: false)

        case "saveSVG":
            let filename = (body["filename"] as? String) ?? "network.svg"
            let content = (body["content"] as? String) ?? ""
            saveTextFile(content: content, defaultName: filename, allowedExt: "svg", reuseCurrentURL: false)

        case "saveZIP":
            let filename = (body["filename"] as? String) ?? "network-sources.zip"
            if let b64 = body["base64"] as? String, let data = Data(base64Encoded: b64) {
                saveBinaryFile(data: data, defaultName: filename, allowedExt: "zip", label: "source archive")
            }

        case "exportPDF":
            let filename = (body["filename"] as? String) ?? "strathclyde-rail.pdf"
            promptExportVectorPDF(defaultName: filename)

        default:
            break
        }
    }

    // MARK: Native File Panels

    private func promptOpenJSON() {
        let panel = NSOpenPanel()
        panel.title = "Open Raildesk Project JSON"
        panel.allowedContentTypes = [.json]
        panel.allowsMultipleSelection = false
        panel.beginSheetModal(for: window) { [weak self] resp in
            guard resp == .OK, let url = panel.url else { return }
            self?.openProjectFile(at: url)
        }
    }

    private func openProjectFile(at url: URL) {
        guard let text = try? String(contentsOf: url, encoding: .utf8) else { return }
        currentFileURL = url
        let escapedJSON = serializeJSString(text)
        let escapedName = serializeJSString(url.lastPathComponent)
        webView.evaluateJavaScript("window.railAPI.loadFromNative(\(escapedJSON), \(escapedName));")
    }

    private func saveTextFile(content: String, defaultName: String, allowedExt: String, reuseCurrentURL: Bool) {
        if reuseCurrentURL, allowedExt == "json", let url = currentFileURL {
            do {
                try content.write(to: url, atomically: true, encoding: .utf8)
                let label = serializeJSString(url.lastPathComponent)
                webView.evaluateJavaScript("window.railAPI.markSaved(\(label));")
            } catch {
                showError("Could not save file: \(error.localizedDescription)")
            }
            return
        }

        let panel = NSSavePanel()
        panel.nameFieldStringValue = defaultName
        if let ut = UTType(filenameExtension: allowedExt) {
            panel.allowedContentTypes = [ut]
        }
        panel.beginSheetModal(for: window) { [weak self] resp in
            guard resp == .OK, let url = panel.url else { return }
            do {
                try content.write(to: url, atomically: true, encoding: .utf8)
                if allowedExt == "json" {
                    self?.currentFileURL = url
                    let label = self?.serializeJSString(url.lastPathComponent) ?? "\"\""
                    self?.webView.evaluateJavaScript("window.railAPI.markSaved(\(label));")
                } else {
                    let msg = self?.serializeJSString("Exported \(url.lastPathComponent).") ?? "\"Exported.\""
                    self?.webView.evaluateJavaScript("window.railAPI.notifyMessage(\(msg));")
                }
            } catch {
                self?.showError("Could not save \(url.lastPathComponent): \(error.localizedDescription)")
            }
        }
    }

    private func saveBinaryFile(data: Data, defaultName: String, allowedExt: String, label: String) {
        let panel = NSSavePanel()
        panel.nameFieldStringValue = defaultName
        if let ut = UTType(filenameExtension: allowedExt) {
            panel.allowedContentTypes = [ut]
        }
        panel.beginSheetModal(for: window) { [weak self] resp in
            guard resp == .OK, let url = panel.url else { return }
            do {
                try data.write(to: url, options: .atomic)
                let msg = self?.serializeJSString("Exported \(url.lastPathComponent).") ?? "\"Exported.\""
                self?.webView.evaluateJavaScript("window.railAPI.notifyMessage(\(msg));")
            } catch {
                self?.showError("Could not export \(label): \(error.localizedDescription)")
            }
        }
    }

    private func promptExportVectorPDF(defaultName: String) {
        let panel = NSSavePanel()
        panel.title = "Export Single-Sheet Vector A3 PDF"
        panel.nameFieldStringValue = defaultName
        panel.allowedContentTypes = [.pdf]
        panel.beginSheetModal(for: window) { [weak self] resp in
            guard resp == .OK, let targetURL = panel.url, let self = self else { return }
            self.webView.evaluateJavaScript("window.railAPI.exportSVGString()") { val, err in
                if let err = err {
                    self.showError("Could not build map SVG: \(err.localizedDescription)")
                    return
                }
                guard let svg = val as? String else { return }
                let exporter = VectorPDFExporter()
                self.pdfExporter = exporter
                exporter.renderSVGToA3PDF(svgMarkup: svg) { result in
                    switch result {
                    case .failure(let error):
                        self.showError("PDF export failed: \(error.localizedDescription)")
                    case .success(let pdfData):
                        do {
                            try pdfData.write(to: targetURL, options: .atomic)
                            let msg = self.serializeJSString("Exported vector A3 PDF to \(targetURL.lastPathComponent).")
                            self.webView.evaluateJavaScript("window.railAPI.notifyMessage(\(msg));")
                        } catch {
                            self.showError("Could not write PDF: \(error.localizedDescription)")
                        }
                    }
                }
            }
        }
    }

    private func serializeJSString(_ text: String) -> String {
        let data = try! JSONSerialization.data(withJSONObject: [text])
        let arr = String(data: data, encoding: .utf8)!
        return String(arr.dropFirst().dropLast())
    }

    private func showError(_ msg: String) {
        let alert = NSAlert()
        alert.messageText = "Raildesk Error"
        alert.informativeText = msg
        alert.alertStyle = .critical
        alert.runModal()
    }

    // MARK: Native Menu Bar

    private func sendMenuAction(_ cmd: String) {
        if cmd == "new" || cmd == "greater-manchester" || cmd == "strathclyde" || cmd == "tyne-wear-tees" || cmd == "tyne-wear-tees-2050" || cmd == "okc-norman-past" || cmd == "okc-norman" || cmd == "okc-norman-2060" || cmd == "junction" {
            currentFileURL = nil
        }
        webView.evaluateJavaScript("window.railAPI && window.railAPI.menuAction('\(cmd)');")
    }

    @objc private func menuDispatch(_ sender: NSMenuItem) {
        guard let cmd = sender.representedObject as? String else { return }
        sendMenuAction(cmd)
    }

    private func makeItem(_ title: String, cmd: String, key: String = "", mods: NSEvent.ModifierFlags = [.command]) -> NSMenuItem {
        let item = NSMenuItem(title: title, action: #selector(menuDispatch(_:)), keyEquivalent: key)
        item.keyEquivalentModifierMask = mods
        item.target = self
        item.representedObject = cmd
        return item
    }

    private func setupMainMenu() {
        let mainMenu = NSMenu()

        // App Menu
        let appItem = NSMenuItem()
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "About Raildesk", action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        appMenu.addItem(.separator())
        appMenu.addItem(withTitle: "Hide Raildesk", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        appMenu.addItem(withTitle: "Quit Raildesk", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = appMenu
        mainMenu.addItem(appItem)

        // File Menu
        let fileItem = NSMenuItem()
        let fileMenu = NSMenu(title: "File")
        fileMenu.addItem(makeItem("New Custom Network", cmd: "new", key: "n"))
        fileMenu.addItem(makeItem("Open Project JSON…", cmd: "open", key: "o"))
        fileMenu.addItem(.separator())
        fileMenu.addItem(makeItem("Load Greater Manchester Rail & Metrolink", cmd: "greater-manchester"))
        fileMenu.addItem(makeItem("Load Strathclyde Rail Starter", cmd: "strathclyde"))
        fileMenu.addItem(makeItem("Load Tyne-Wear-Tees Rail & Metro", cmd: "tyne-wear-tees"))
        fileMenu.addItem(makeItem("Load Tyne-Wear-Tees 2050 Vision", cmd: "tyne-wear-tees-2050"))
        fileMenu.addItem(makeItem("Load OKC–Norman Historic Rail & Interurban", cmd: "okc-norman-past"))
        fileMenu.addItem(makeItem("Load OKC–Norman Rail, Transit & Freight", cmd: "okc-norman"))
        fileMenu.addItem(makeItem("Load OKC–Norman 2060 Vision", cmd: "okc-norman-2060"))
        fileMenu.addItem(makeItem("Load Exchange Junction Study", cmd: "junction"))
        fileMenu.addItem(.separator())
        fileMenu.addItem(makeItem("Save Project", cmd: "save", key: "s"))
        fileMenu.addItem(makeItem("Save Project As…", cmd: "saveAs", key: "S", mods: [.command, .shift]))
        fileMenu.addItem(.separator())
        fileMenu.addItem(makeItem("Export Single-Sheet A3 PDF…", cmd: "exportPDF", key: "E", mods: [.command, .shift]))
        fileMenu.addItem(makeItem("Export Clean Vector SVG…", cmd: "exportSVG"))
        fileMenu.addItem(makeItem("Export Editable Source ZIP…", cmd: "exportZIP"))
        fileItem.submenu = fileMenu
        mainMenu.addItem(fileItem)

        // Edit Menu
        let editItem = NSMenuItem()
        let editMenu = NSMenu(title: "Edit")
        editMenu.addItem(makeItem("Undo Map Edit", cmd: "undo", key: "z"))
        editMenu.addItem(makeItem("Redo Map Edit", cmd: "redo", key: "Z", mods: [.command, .shift]))
        editMenu.addItem(.separator())
        editMenu.addItem(withTitle: "Cut", action: #selector(NSText.cut(_:)), keyEquivalent: "x")
        editMenu.addItem(withTitle: "Copy", action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        editMenu.addItem(withTitle: "Paste", action: #selector(NSText.paste(_:)), keyEquivalent: "v")
        editMenu.addItem(withTitle: "Select All", action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        editMenu.addItem(.separator())
        editMenu.addItem(makeItem("Snap Network to 0/45/90° Octilinear", cmd: "octilinearSnap"))
        editItem.submenu = editMenu
        mainMenu.addItem(editItem)

        // View Menu
        let viewItem = NSMenuItem()
        let viewMenu = NSMenu(title: "View")
        viewMenu.addItem(makeItem("Zoom In", cmd: "zoomIn", key: "="))
        viewMenu.addItem(makeItem("Zoom Out", cmd: "zoomOut", key: "-"))
        viewMenu.addItem(makeItem("Fit Sheet to Window", cmd: "zoomFit", key: "0"))
        viewMenu.addItem(.separator())
        viewMenu.addItem(makeItem("Toggle Proposed Corridors", cmd: "toggleProposals"))
        viewMenu.addItem(makeItem("Toggle Schematic Water Layer", cmd: "toggleWater"))
        viewMenu.addItem(makeItem("Toggle Bend-Point Handles", cmd: "toggleVias"))
        viewItem.submenu = viewMenu
        mainMenu.addItem(viewItem)

        // Window Menu
        let winItem = NSMenuItem()
        let winMenu = NSMenu(title: "Window")
        winMenu.addItem(withTitle: "Minimize", action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m")
        winMenu.addItem(withTitle: "Zoom", action: #selector(NSWindow.performZoom(_:)), keyEquivalent: "")
        winItem.submenu = winMenu
        mainMenu.addItem(winItem)

        NSApp.mainMenu = mainMenu
        NSApp.windowsMenu = winMenu
    }
}

// MARK: - Locate Embedded or Repo web/ Directory & Entrypoint

func locateWebRoot() -> URL {
    if let resURL = Bundle.main.resourceURL {
        let bundled = resURL.appendingPathComponent("web")
        if FileManager.default.fileExists(atPath: bundled.appendingPathComponent("index.html").path) {
            return bundled
        }
    }
    let execDir = URL(fileURLWithPath: CommandLine.arguments[0]).standardizedFileURL.deletingLastPathComponent()
    for rel in ["../Resources/web", "../../web", "../web", "web"] {
        let candidate = execDir.appendingPathComponent(rel).standardizedFileURL
        if FileManager.default.fileExists(atPath: candidate.appendingPathComponent("index.html").path) {
            return candidate
        }
    }
    let cwdWeb = URL(fileURLWithPath: FileManager.default.currentDirectoryPath).appendingPathComponent("web")
    return cwdWeb
}

let args = Array(CommandLine.arguments.dropFirst())
let webRoot = locateWebRoot()

if let renderIdx = args.firstIndex(of: "--render") {
    guard renderIdx + 2 < args.count else {
        fputs("Usage: Raildesk --render <input.json> <output.pdf|.svg> [--no-proposals] [--no-water]\n", stderr)
        exit(2)
    }
    let inURL = URL(fileURLWithPath: args[renderIdx + 1]).standardizedFileURL
    let outURL = URL(fileURLWithPath: args[renderIdx + 2]).standardizedFileURL
    let noProposals = args.contains("--no-proposals")
    let noWater = args.contains("--no-water")

    let app = NSApplication.shared
    app.setActivationPolicy(.accessory)
    let renderer = HeadlessRenderer(
        webRoot: webRoot,
        projectURL: inURL,
        outputURL: outURL,
        noProposals: noProposals,
        noWater: noWater
    )
    withExtendedLifetime(renderer) {
        renderer.start()
        app.run()
    }
} else {
    let initialFile: URL? = args.first.flatMap { arg in
        arg.hasPrefix("-") ? nil : URL(fileURLWithPath: arg).standardizedFileURL
    }
    let app = NSApplication.shared
    app.setActivationPolicy(.regular)
    let delegate = AppDelegate(webRoot: webRoot, initialFile: initialFile)
    app.delegate = delegate
    withExtendedLifetime(delegate) {
        app.run()
    }
}
