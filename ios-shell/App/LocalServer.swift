import Foundation
import Network

/// Servidor web minimo dentro de la app: sirve los archivos del reproductor (carpeta player-web
/// incluida en la app) en http://localhost:<puerto>. Solo escucha en el propio iPhone (127.0.0.1).
final class LocalServer {
    let port: UInt16
    private let root: URL
    private var listener: NWListener?
    private let queue = DispatchQueue(label: "mimusica.localserver")

    init(root: URL, port: UInt16) {
        self.root = root.standardizedFileURL
        self.port = port
    }

    var isRunning: Bool {
        if case .ready = listener?.state { return true }
        return false
    }

    func start() {
        stop()
        do {
            let params = NWParameters.tcp
            params.allowLocalEndpointReuse = true
            params.requiredLocalEndpoint = NWEndpoint.hostPort(host: "127.0.0.1",
                                                               port: NWEndpoint.Port(rawValue: port)!)
            let listener = try NWListener(using: params)
            listener.newConnectionHandler = { [weak self] conn in self?.handle(conn) }
            listener.stateUpdateHandler = { state in
                NSLog("[MiMusica] Servidor local: \(state)")
            }
            listener.start(queue: queue)
            self.listener = listener
        } catch {
            NSLog("[MiMusica] No se pudo arrancar el servidor local: \(error)")
        }
    }

    func stop() {
        listener?.cancel()
        listener = nil
    }

    private func handle(_ conn: NWConnection) {
        conn.start(queue: queue)
        conn.receive(minimumIncompleteLength: 1, maximumLength: 65536) { [weak self] data, _, _, _ in
            guard let self = self, let data = data, let request = String(data: data, encoding: .utf8) else {
                conn.cancel()
                return
            }
            let response = self.response(for: request)
            conn.send(content: response, completion: .contentProcessed { _ in conn.cancel() })
        }
    }

    private func response(for request: String) -> Data {
        let firstLine = request.components(separatedBy: "\r\n").first ?? ""
        let parts = firstLine.components(separatedBy: " ")
        var path = parts.count > 1 ? parts[1] : "/"
        if let q = path.firstIndex(of: "?") { path = String(path[..<q]) }
        path = path.removingPercentEncoding ?? path
        if path.hasSuffix("/") { path += "index.html" }

        let fileURL = root.appendingPathComponent(String(path.drop(while: { $0 == "/" }))).standardizedFileURL
        var status = "200 OK"
        var contentType = "text/plain; charset=utf-8"
        var body = Data("no encontrado".utf8)

        // Solo se sirven archivos dentro de la carpeta del reproductor.
        if fileURL.path.hasPrefix(root.path), let data = try? Data(contentsOf: fileURL) {
            body = data
            contentType = LocalServer.mimeType(for: fileURL.pathExtension)
        } else {
            status = "404 Not Found"
        }

        let head = "HTTP/1.1 \(status)\r\n" +
            "Content-Type: \(contentType)\r\n" +
            "Content-Length: \(body.count)\r\n" +
            "Cache-Control: no-cache\r\n" +
            "Connection: close\r\n\r\n"
        var out = Data(head.utf8)
        out.append(body)
        return out
    }

    static func mimeType(for ext: String) -> String {
        switch ext.lowercased() {
        case "html": return "text/html; charset=utf-8"
        case "js": return "application/javascript; charset=utf-8"
        case "css": return "text/css; charset=utf-8"
        case "json": return "application/json; charset=utf-8"
        case "png": return "image/png"
        case "jpg", "jpeg": return "image/jpeg"
        case "svg": return "image/svg+xml"
        default: return "application/octet-stream"
        }
    }
}
