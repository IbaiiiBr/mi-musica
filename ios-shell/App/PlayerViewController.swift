import UIKit
import WebKit
import AVFoundation
import MediaPlayer

/// Contenedor nativo del reproductor web.
/// - Carga la pagina del reproductor en un WKWebView.
/// - Recibe de la pagina la cancion actual y la muestra en la pantalla bloqueada.
/// - Envia a la pagina los botones de la pantalla bloqueada / auriculares.
/// - Avisa a la pagina cuando la app pasa a segundo plano, para que reanude si iOS la pausa.
final class PlayerViewController: UIViewController, WKScriptMessageHandler, WKNavigationDelegate, WKUIDelegate {
    private var webView: WKWebView!
    private var artworkURL: String?
    private var artwork: MPMediaItemArtwork?

    override var preferredStatusBarStyle: UIStatusBarStyle { .lightContent }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = UIColor(red: 0.055, green: 0.055, blue: 0.07, alpha: 1)

        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = true
        config.mediaTypesRequiringUserActionForPlayback = []
        config.allowsPictureInPictureMediaPlayback = true

        let content = WKUserContentController()
        content.add(self, name: "native")
        content.addUserScript(WKUserScript(source: "window.__NATIVE__ = true;",
                                           injectionTime: .atDocumentStart, forMainFrameOnly: true))
        config.userContentController = content

        webView = WKWebView(frame: view.bounds, configuration: config)
        webView.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        webView.navigationDelegate = self
        webView.uiDelegate = self
        webView.isOpaque = false
        webView.backgroundColor = view.backgroundColor
        webView.scrollView.contentInsetAdjustmentBehavior = .never
        if #available(iOS 16.4, *) { webView.isInspectable = true }
        view.addSubview(webView)

        loadPlayer()

        setupRemoteCommands()

        let nc = NotificationCenter.default
        nc.addObserver(self, selector: #selector(didEnterBackground),
                       name: UIApplication.didEnterBackgroundNotification, object: nil)
        nc.addObserver(self, selector: #selector(willEnterForeground),
                       name: UIApplication.willEnterForegroundNotification, object: nil)
        nc.addObserver(self, selector: #selector(audioInterruption(_:)),
                       name: AVAudioSession.interruptionNotification, object: nil)
    }

    // MARK: - Carga del reproductor

    private static let localPort: UInt16 = 8765
    private var server: LocalServer?

    private var playerMode: String {
        (Bundle.main.object(forInfoDictionaryKey: "PlayerURL") as? String) ?? "local"
    }

    private func loadPlayer() {
        if playerMode == "local" {
            guard let root = Bundle.main.resourceURL?.appendingPathComponent("player-web") else { return }
            let server = LocalServer(root: root, port: PlayerViewController.localPort)
            server.start()
            self.server = server
            playerURL = URL(string: "http://localhost:\(PlayerViewController.localPort)/index.html")
            // Pequena espera para que el servidor este escuchando antes de cargar la pagina.
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.3) { [weak self] in
                guard let self = self, let url = self.playerURL else { return }
                self.webView.load(URLRequest(url: url))
            }
        } else if let url = URL(string: playerMode) {
            playerURL = url
            webView.load(URLRequest(url: url))
        }
    }

    private var playerURL: URL?
    private var loadRetries = 0

    // Si la pagina no carga (p. ej. el servidor aun no estaba listo), se reintenta hasta 5 veces.
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        NSLog("[MiMusica] Fallo al cargar el reproductor: \(error)")
        guard loadRetries < 5, let url = playerURL else { return }
        loadRetries += 1
        DispatchQueue.main.asyncAfter(deadline: .now() + 1) { [weak self] in
            guard let self = self else { return }
            if self.playerMode == "local", self.server?.isRunning != true { self.server?.start() }
            self.webView.load(URLRequest(url: url))
        }
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        loadRetries = 0
    }

    // MARK: - Mensajes de la pagina -> nativo

    func userContentController(_ userContentController: WKUserContentController,
                               didReceive message: WKScriptMessage) {
        guard let body = message.body as? [String: Any], let type = body["type"] as? String else { return }
        switch type {
        case "nowPlaying":
            updateNowPlaying(body)
        case "log":
            NSLog("[MiMusica] \(body["text"] ?? "")")
        default:
            break
        }
    }

    private func updateNowPlaying(_ info: [String: Any]) {
        var np: [String: Any] = [:]
        np[MPMediaItemPropertyTitle] = info["title"] as? String ?? ""
        np[MPMediaItemPropertyArtist] = info["artist"] as? String ?? ""
        if let d = info["duration"] as? Double { np[MPMediaItemPropertyPlaybackDuration] = d }
        if let p = info["position"] as? Double { np[MPNowPlayingInfoPropertyElapsedPlaybackTime] = p }
        let playing = info["playing"] as? Bool ?? false
        np[MPNowPlayingInfoPropertyPlaybackRate] = playing ? 1.0 : 0.0
        if let art = artwork { np[MPMediaItemPropertyArtwork] = art }
        MPNowPlayingInfoCenter.default().nowPlayingInfo = np
        MPNowPlayingInfoCenter.default().playbackState = playing ? .playing : .paused

        if let urlString = info["artwork"] as? String, urlString != artworkURL, let url = URL(string: urlString) {
            artworkURL = urlString
            URLSession.shared.dataTask(with: url) { [weak self] data, _, _ in
                guard let data = data, let image = UIImage(data: data) else { return }
                DispatchQueue.main.async {
                    let art = MPMediaItemArtwork(boundsSize: image.size) { _ in image }
                    self?.artwork = art
                    var current = MPNowPlayingInfoCenter.default().nowPlayingInfo ?? [:]
                    current[MPMediaItemPropertyArtwork] = art
                    MPNowPlayingInfoCenter.default().nowPlayingInfo = current
                }
            }.resume()
        }
    }

    // MARK: - Nativo -> pagina

    private func js(_ code: String) {
        webView.evaluateJavaScript(code, completionHandler: nil)
    }

    private func setupRemoteCommands() {
        let center = MPRemoteCommandCenter.shared()
        center.playCommand.addTarget { [weak self] _ in self?.js("window.engine && engine.remote('play')"); return .success }
        center.pauseCommand.addTarget { [weak self] _ in self?.js("window.engine && engine.remote('pause')"); return .success }
        center.togglePlayPauseCommand.addTarget { [weak self] _ in self?.js("window.engine && engine.remote('toggle')"); return .success }
        center.nextTrackCommand.addTarget { [weak self] _ in self?.js("window.engine && engine.remote('next')"); return .success }
        center.previousTrackCommand.addTarget { [weak self] _ in self?.js("window.engine && engine.remote('prev')"); return .success }
        center.changePlaybackPositionCommand.addTarget { [weak self] event in
            guard let e = event as? MPChangePlaybackPositionCommandEvent else { return .commandFailed }
            self?.js("window.engine && engine.remote('seek', \(e.positionTime))")
            return .success
        }
    }

    @objc private func didEnterBackground() {
        try? AVAudioSession.sharedInstance().setActive(true)
        js("window.engine && engine.nativeLifecycle('background')")
    }

    @objc private func willEnterForeground() {
        if playerMode == "local", server?.isRunning != true { server?.start() }
        js("window.engine && engine.nativeLifecycle('foreground')")
    }

    @objc private func audioInterruption(_ note: Notification) {
        guard let raw = note.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt,
              let type = AVAudioSession.InterruptionType(rawValue: raw) else { return }
        if type == .began {
            js("window.engine && engine.nativeLifecycle('interruption-began')")
        } else {
            try? AVAudioSession.sharedInstance().setActive(true)
            let opts = AVAudioSession.InterruptionOptions(
                rawValue: note.userInfo?[AVAudioSessionInterruptionOptionKey] as? UInt ?? 0)
            js("window.engine && engine.nativeLifecycle('interruption-ended', \(opts.contains(.shouldResume)))")
        }
    }

    // Enlaces externos (p. ej. pulsar el logo de YouTube) se abren fuera, no dentro del reproductor.
    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        if navigationAction.targetFrame?.isMainFrame == true,
           navigationAction.navigationType == .linkActivated,
           let url = navigationAction.request.url {
            UIApplication.shared.open(url)
            decisionHandler(.cancel)
            return
        }
        decisionHandler(.allow)
    }

    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for navigationAction: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let url = navigationAction.request.url { UIApplication.shared.open(url) }
        return nil
    }
}
