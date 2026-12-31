@tool(id: "org.adaengine.tinyasr", name: "TinyASR", version: "1.1.0", api: 5,
      platforms: ["windows", "linux"], permissions: ["speech", "process"])
class TinyASR {
    var worker;
    var inbox;
    var phase = "idle";
    var committed = "";

    func activate(editor) {
        editor.speech.register(["en", "ru", "uk"], "f32le-16000-mono");
    }

    func reject(editor) {
        if (phase != "failed") {
            phase = "failed";
            editor.speech.fail("invalidReply");
        }
    }

    func onSpeechEvent(editor, request) {
        var action = request["status"];
        if (action == "start" && phase == "idle") {
            var language = request["language"];
            if (language != "en" && language != "ru" && language != "uk") { reject(editor); return; }
            committed = "";
            inbox = editor.bytes.utf8("");
            phase = "starting";
            worker = editor.process.spawn("recognizer", [language]);
            return;
        }
        if (action == "cancel") {
            if (worker != null) { editor.system.cancel(worker); }
            phase = "cancelled";
            return;
        }
        if (phase != "ready") { reject(editor); return; }
        if (action == "finish") {
            phase = "finishing";
            editor.process.write(worker, editor.bytes.pack(0, 4, "le"));
            return;
        }
        if (action != "audio") { reject(editor); return; }
        var pcm = request["data"];
        var size = editor.bytes.size(pcm);
        if (size == 0 || size > 16384 || size % 4 != 0) { reject(editor); return; }
        phase = "waiting";
        var header = editor.bytes.pack(size, 4, "le");
        editor.process.write(worker, editor.bytes.concat(header, pcm));
    }

    func appendWords(base, words) {
        if (base == null || words == null) { return null; }
        var text = base;
        var index = 0;
        while (index < words.count) {
            var word = words[index];
            if (word["text"] == null) { return null; }
            if (word["join"] != true && text != "") { text += " "; }
            text += word["text"];
            index += 1;
        }
        return text;
    }

    func reduceWords(editor, messages) {
        var preview = null;
        var index = 0;
        while (index < messages.count) {
            var item = messages[index];
            var kind = item["type"];
            if (kind == "commit" || kind == "replace") {
                if (kind == "replace") { committed = ""; }
                committed = appendWords(committed, item["words"]);
                if (committed == null) { reject(editor); return; }
                preview = committed;
            } else if (kind == "partial") {
                preview = appendWords(appendWords(committed, item["open"]), item["tail"]);
                if (preview == null) { reject(editor); return; }
            } else if (kind != "eou") { reject(editor); return; }
            index += 1;
        }
        if (phase == "finishing") {
            phase = "exiting";
            return;
        }
        if (preview != null) { editor.speech.preview(preview); }
        phase = "ready";
        editor.speech.ready();
    }

    func receive(editor, chunk) {
        if (phase != "starting" && phase != "waiting" && phase != "finishing") { reject(editor); return; }
        inbox = editor.bytes.concat(inbox, chunk);
        var available = editor.bytes.size(inbox);
        if (available < 4) { return; }
        var size = editor.bytes.read(inbox, 0, 4, "le");
        if (size <= 0 || size > 262144 || available > size + 4) { reject(editor); return; }
        if (available < size + 4) { return; }
        var text = editor.bytes.text(editor.bytes.slice(inbox, 4, size));
        inbox = editor.bytes.utf8("");
        if (text == null) { reject(editor); return; }
        var parsed = editor.json.parse(text);
        if (!parsed["ok"] || parsed["value"] == null) { reject(editor); return; }
        var message = parsed["value"];
        if (phase == "starting") {
            if (message["ready"] != 1) { reject(editor); return; }
            phase = "ready";
            editor.speech.ready();
            return;
        }
        reduceWords(editor, message);
    }

    func onSystemEvent(editor, reply) {
        var status = reply["status"];
        if (phase == "cancelled" || phase == "failed") { return; }
        if (status == "failed" || status == "cancelled") { reject(editor); return; }
        if (reply["ticket"] != worker) { return; }
        var payload = reply["payload"];
        if (status == "data") {
            if (payload["channel"] == "stdout") { receive(editor, payload["data"]); }
        } else if (status == "completed") {
            if (phase != "exiting" || payload["exitCode"] != 0) { reject(editor); return; }
            phase = "done";
            editor.speech.finish(committed);
        }
    }
}
