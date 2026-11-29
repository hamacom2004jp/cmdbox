const agentchat = {};
/**
 * AgentChatのエンドポイント。
 * `cmdbox_runner`はエージェントランナーの設定名を示します。
 */
agentchat.endpoint = "/agent/chat/sse/cmdbox_runner";
agentchat.chatForm = document.getElementById("chatForm");
agentchat.chatInput = document.getElementById("chatInput");
agentchat.chatLog = document.getElementById("chatLog");
agentchat.chatSend = document.getElementById("chatSend");
agentchat.chatSettings = document.getElementById("chatSettings");
agentchat.chatSection = document.getElementById("chatSection");
agentchat.chatMaximize = document.getElementById("chatMaximize");
agentchat.apiKeyDialog = document.getElementById("apiKeyDialog");
agentchat.apiKeyForm = document.getElementById("apiKeyForm");
agentchat.apiKeyInput = document.getElementById("apiKeyInput");
agentchat.apiKeySave = document.getElementById("apiKeySave");
agentchat.apiKeyClear = document.getElementById("apiKeyClear");
agentchat.apiKeyClose = document.getElementById("apiKeyClose");
agentchat.apiKeyStorageKey = "agentchat.apiKey";
agentchat.apiKey = "";
agentchat.chatInputMaxLines = 10;
agentchat.isMaximized = false;
agentchat.chatLogHeight = agentchat.chatLog.style.height;
agentchat.chatLogWidth = agentchat.chatLog.style.width;
/**
 * 初期化処理を行います。
 */
agentchat.init = () => {
    agentchat.loadApiKey();
    agentchat.bindApiKeyModal();
    agentchat.bindChatInputAutoResize();
    agentchat.adjustChatInputHeight();
    agentchat.chatMaximize.addEventListener("click", () => {
        agentchat.isMaximized = !agentchat.isMaximized;
        agentchat.chatSection.classList.toggle("position-fixed", agentchat.isMaximized);
        agentchat.chatSection.classList.toggle("top-0", agentchat.isMaximized);
        agentchat.chatSection.classList.toggle("start-0", agentchat.isMaximized);
        agentchat.chatSection.classList.toggle("vw-100", agentchat.isMaximized);
        agentchat.chatSection.classList.toggle("vh-100", agentchat.isMaximized);
        agentchat.chatSection.classList.toggle("rounded-0", agentchat.isMaximized);
        agentchat.chatSection.classList.toggle("border-0", agentchat.isMaximized);
        agentchat.chatSection.classList.toggle("d-flex", agentchat.isMaximized);
        agentchat.chatSection.classList.toggle("flex-column", agentchat.isMaximized);
        agentchat.chatLog.classList.toggle("flex-grow-1", agentchat.isMaximized);
        agentchat.chatSection.style.zIndex = agentchat.isMaximized ? "1050" : "";
        agentchat.chatLog.style.height = agentchat.isMaximized ? "auto" : agentchat.chatLogHeight;
        agentchat.chatLog.style.width = agentchat.isMaximized ? "" : agentchat.chatLogWidth;
        document.body.classList.toggle("overflow-hidden", agentchat.isMaximized);

        const icon = agentchat.chatMaximize.querySelector("i");
        icon.classList.toggle("fa-window-maximize", !agentchat.isMaximized);
        icon.classList.toggle("fa-window-restore", agentchat.isMaximized);
        const label = agentchat.isMaximized ? "通常表示" : "最大表示";
        agentchat.chatMaximize.setAttribute("aria-label", label);
        agentchat.chatMaximize.setAttribute("aria-pressed", String(agentchat.isMaximized));
        agentchat.chatMaximize.title = label;
        agentchat.chatLog.scrollTop = agentchat.chatLog.scrollHeight;
    });
    /**
     * チャットフォームの送信イベントを処理します。
     */
    agentchat.chatForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const text = agentchat.chatInput.value.trim();
        if (!text) return;
        agentchat.appendMessage(text, "user");
        agentchat.chatInput.value = "";
        agentchat.adjustChatInputHeight();
        agentchat.chatSend.disabled = true;
        try {
            await agentchat.postAndReadSSE(text);
        } catch (error) {
            agentchat.appendMessage(String(error && error.message ? error.message : error), "error");
        } finally {
            agentchat.chatSend.disabled = false;
            agentchat.chatInput.focus();
        }
    });
    /**
     * チャット入力欄でCtrl+EnterまたはCmd+Enterが押された場合にフォームを送信します。
     */
    agentchat.chatInput.addEventListener("keydown", (event) => {
        if (event.key !== "Enter") return;
        if (!(event.ctrlKey || event.metaKey)) return;
        event.preventDefault();
        if (typeof agentchat.chatForm.requestSubmit === "function") {
            agentchat.chatForm.requestSubmit();
        } else {
            agentchat.chatForm.dispatchEvent(new Event("submit", { cancelable: true }));
        }
    });
    // 互換性確保のためのスタブ
    mcpapps_host.executeToolOnServer = async (toolName, params) => {
        return {warn: "Not implemented"};
    };
    var cmdbox = {};
    cmdbox.change_color_mode = async (color_mode=undefined, nosignin=false) => {
        if (!color_mode) return;
        const html = $('html');
        html.attr('data-bs-theme', color_mode);
    };
};
/**
 * チャット入力欄の自動リサイズイベントを設定します。
 */
agentchat.bindChatInputAutoResize = () => {
    if (!agentchat.chatInput) return;
    agentchat.chatInput.style.overflowY = "hidden";
    agentchat.chatInput.addEventListener("input", () => {
        agentchat.adjustChatInputHeight();
    });
};
/**
 * チャット入力欄の高さを内容に応じて最大10行まで自動調整します。
 */
agentchat.adjustChatInputHeight = () => {
    if (!agentchat.chatInput) return;

    const styles = window.getComputedStyle(agentchat.chatInput);
    let lineHeight = parseFloat(styles.lineHeight);
    if (!Number.isFinite(lineHeight) || lineHeight <= 0) {
        lineHeight = 20;
    }
    const paddingTop = parseFloat(styles.paddingTop) || 0;
    const paddingBottom = parseFloat(styles.paddingBottom) || 0;
    const maxHeight = (lineHeight * agentchat.chatInputMaxLines) + paddingTop + paddingBottom;

    agentchat.chatInput.style.height = "auto";
    const nextHeight = Math.min(agentchat.chatInput.scrollHeight, maxHeight);
    agentchat.chatInput.style.height = `${nextHeight}px`;
    agentchat.chatInput.style.overflowY = agentchat.chatInput.scrollHeight > maxHeight ? "auto" : "hidden";
};
/**
 * 保存済みAPIキーを読み込みます。
 */
agentchat.loadApiKey = () => {
    try {
        const key = localStorage.getItem(agentchat.apiKeyStorageKey);
        agentchat.apiKey = key ? key.trim() : "";
    } catch (_error) {
        agentchat.apiKey = "";
    }
    agentchat.updateApiKeyUi();
};
/**
 * APIキー設定ダイアログ関連のイベントを設定します。
 */
agentchat.bindApiKeyModal = () => {
    if (!agentchat.chatSettings || !agentchat.apiKeyDialog) return;

    agentchat.chatSettings.addEventListener("click", () => {
        if (agentchat.apiKeyInput) {
            agentchat.apiKeyInput.value = agentchat.apiKey || "";
        }
        if (typeof agentchat.apiKeyDialog.showModal === "function") {
            agentchat.apiKeyDialog.showModal();
        } else {
            agentchat.apiKeyDialog.setAttribute("open", "open");
        }
        agentchat.apiKeyInput?.focus();
    });

    agentchat.apiKeySave?.addEventListener("click", () => {
        const nextKey = (agentchat.apiKeyInput?.value || "").trim();
        agentchat.apiKey = nextKey;
        try {
            if (nextKey) {
                localStorage.setItem(agentchat.apiKeyStorageKey, nextKey);
            } else {
                localStorage.removeItem(agentchat.apiKeyStorageKey);
            }
        } catch (_error) {
            // 保存失敗時はメモリ上の値のみ利用
        }
        agentchat.updateApiKeyUi();
        agentchat.closeApiKeyDialog();
    });

    agentchat.apiKeyClear?.addEventListener("click", () => {
        agentchat.apiKey = "";
        if (agentchat.apiKeyInput) {
            agentchat.apiKeyInput.value = "";
        }
        try {
            localStorage.removeItem(agentchat.apiKeyStorageKey);
        } catch (_error) {
            // no-op
        }
        agentchat.updateApiKeyUi();
    });

    agentchat.apiKeyClose?.addEventListener("click", () => {
        agentchat.closeApiKeyDialog();
    });

    agentchat.apiKeyDialog.addEventListener("click", (event) => {
        const rect = agentchat.apiKeyDialog.getBoundingClientRect();
        const inDialog = (
            event.clientX >= rect.left
            && event.clientX <= rect.right
            && event.clientY >= rect.top
            && event.clientY <= rect.bottom
        );
        if (!inDialog) {
            agentchat.closeApiKeyDialog();
        }
    });

    agentchat.apiKeyForm?.addEventListener("submit", (event) => {
        event.preventDefault();
    });
};
/**
 * APIキー設定状態に応じてボタンの表示を更新します。
 */
agentchat.updateApiKeyUi = () => {
    if (!agentchat.chatSettings) return;
    const hasKey = !!agentchat.apiKey;
    agentchat.chatSettings.classList.toggle("btn-success", hasKey);
    agentchat.chatSettings.classList.toggle("btn-outline-secondary", !hasKey);
    const label = hasKey ? "APIキー設定（保存済み）" : "APIキー設定";
    agentchat.chatSettings.setAttribute("aria-label", label);
    agentchat.chatSettings.title = label;
};
/**
 * APIキー設定ダイアログを閉じます。
 */
agentchat.closeApiKeyDialog = () => {
    if (!agentchat.apiKeyDialog) return;
    if (typeof agentchat.apiKeyDialog.close === "function") {
        agentchat.apiKeyDialog.close();
    } else {
        agentchat.apiKeyDialog.removeAttribute("open");
    }
};
/**
 * メッセージをチャットログに追加します。
 * @param {string} text - 追加するメッセージの内容
 * @param {string} role - メッセージの役割（"user"、"agent"、"error"など）
 */
agentchat.appendMessage = (text, role) => {
    const el = document.createElement("div");
    if (role === "user") {
        el.className = "align-self-end border border-info-subtle bg-info-subtle rounded px-3 py-2 small text-break";
        el.style.maxWidth = "88%";
    } else if (role === "error") {
        el.className = "w-100 border border-danger-subtle bg-danger-subtle text-danger rounded px-3 py-2 small text-break";
    } else {
        el.className = "align-self-start border border-secondary-subtle bg-body rounded px-3 py-2 small text-break";
        //el.style.maxWidth = `${Math.round(agentchat.chatLog.clientWidth * 0.88)}px`;
        el.style.width = `88%`;
    }
    el.textContent = text;
    agentchat.chatLog.appendChild(el);
    agentchat.chatLog.scrollTop = agentchat.chatLog.scrollHeight;
    return el;
};
/**
 * SSEの読み込み中メッセージを表示します。
 * @param {HTMLElement} agentBubble - エージェントのメッセージバブル要素
 * @returns {HTMLElement} - 作成された読み込み中メッセージ要素
 */
agentchat.showLoading = (agentBubble) => {
    agentchat.hideLoading();
    if (agentBubble?.firstChild?.nodeName=='BR') agentBubble.firstChild.remove();
    const loadingMessage = document.createElement("div");
    loadingMessage.className = "sse-loading d-flex align-items-center gap-2 text-secondary";
    loadingMessage.setAttribute("role", "status");
    const loadingSpinner = document.createElement("span");
    loadingSpinner.className = "spinner-border spinner-border-sm";
    loadingSpinner.setAttribute("aria-hidden", "true");
    const loadingText = document.createElement("span");
    loadingText.textContent = "応答を受信中...";
    loadingMessage.append(loadingSpinner, loadingText);
    agentBubble.appendChild(loadingMessage);
    return loadingMessage;
};
/**
 * SSEの読み込み中メッセージを非表示にします。
 */
agentchat.hideLoading = () => {
    if (document.querySelector(".sse-loading")) {
        document.querySelector(".sse-loading").remove();
    }
};
/**
 * ユーザーのメッセージを送信し、SSEで応答を受信します。
 * @param {string} userText - ユーザーのメッセージ
 * @returns {Promise<void>}
 */
agentchat.postAndReadSSE = async (userText) => {
    // ユーザーのメッセージをPOSTしてSSEで応答を受信する処理を開始します。
    const headers = {"Content-Type": "application/json"};
    if (agentchat.apiKey) {
        headers["Authorization"] = `Bearer ${agentchat.apiKey}`;
    }
    const response = await fetch(agentchat.endpoint, {
        method: "POST",
        headers,
        body: JSON.stringify({ message: userText })
    });
    if (!response.ok) {
        const bodyText = await response.text().catch(() => "");
        throw new Error("HTTP " + response.status + " " + response.statusText + (bodyText ? "\n" + bodyText : ""));
    }

    if (!response.body) {
        throw new Error("レスポンスボディが空です。");
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";
    const agentBubble = agentchat.appendMessage("", "agent");
    agentchat.showLoading(agentBubble);
    while (true) {
        const result = await reader.read();
        if (result.done) break;

        buffer += decoder.decode(result.value, { stream: true });
        const lines = buffer.split(/\r?\n/);
        buffer = lines.pop() || "";

        for (const line of lines) {
            const trimmed = line.trim();
            if (!trimmed) continue;
            agentchat.extractMessageFromPacket(trimmed, agentBubble);
        }
    }
    if (buffer.trim()) {
        agentchat.extractMessageFromPacket(buffer.trim(), agentBubble);
    }
    agentchat.hideLoading();
    if (!agentBubble.textContent.trim() && !agentBubble.querySelector("iframe")) {
        agentBubble.textContent = "(応答なし)";
    }
};
/**
 * SSEパケットからメッセージを抽出します。
 * @param {string} raw - 生のSSEパケット
 * @returns {string} 抽出されたメッセージ
 */
agentchat.extractMessageFromPacket = (raw, agentBubble) => {
    const writeChunk = (text, agentBubble) => {
        if (!text) return;
        if (agentBubble.hasChildNodes()) {
            agentBubble.appendChild(document.createElement("br"));
        }
        agentBubble.appendChild(document.createTextNode(text));
        agentchat.showLoading(agentBubble);
        agentchat.chatLog.scrollTop = agentchat.chatLog.scrollHeight;
    };
    try {
        console.log(raw);
        const packet = JSON.parse(raw);
        if (packet && packet.warn) {
            writeChunk("WARN: " + packet.warn, agentBubble);
            return;
        }
        if (packet && packet.end) return;
        if (packet && packet.success) {
            const success = packet.success;
            if (typeof success === "string") {
                if (!success) return;
                writeChunk(success, agentBubble);
                return;
            }
            // 構造化データが存在するかどうかを確認
            const hasStructured = !!(
                (success.function_calls && success.function_calls.length > 0) ||
                (success.function_responses && success.function_responses.length > 0) ||
                (success.render_ui_widgets && success.render_ui_widgets.length > 0) ||
                (success.artifact_delta && Object.keys(success.artifact_delta).length > 0) ||
                (success.artifacts && success.artifacts.length > 0)
            );
            // メッセージが存在するかどうかを確認
            const hasMessage = typeof success.message === "string" && success.message.length > 0;
            if (success.flags && success.flags.turn_complete && !hasMessage && !hasStructured) return;
            if (!hasMessage && !hasStructured) return;
            // メッセージと構造化データを結合して返す
            if (hasMessage) {
                try {
                    // 構造化メッセージの解析
                    const content = JSON.parse(success.message);
                    for (const msg of content.message) {
                        if (msg && msg.content_type=='text'){
                            if(msg.content_name) writeChunk(msg.content_name, agentBubble);
                            if(msg.content_body_b64) {
                                try {
                                    writeChunk(atob(msg.content_body_b64), agentBubble);
                                } catch (error) {
                                    // base64 デコードに失敗した場合はそのまま表示
                                    writeChunk(msg.content_body_b64, agentBubble);
                                    console.warn("Failed to decode base64 content:", error);
                                }
                            }
                            if(msg.content_link) writeChunk(msg.content_link, agentBubble);
                        }
                    }
                } catch (_e) {
                    if (success && success.message) {
                        writeChunk(success.message, agentBubble);
                    }
                }
            }
            // 関数呼び出しが存在するかどうかを確認
            if (success.function_calls && success.function_calls.length > 0) {
                const latestCall = success.function_calls[success.function_calls.length - 1];
                const callName = latestCall && latestCall.name ? latestCall.name : "(unknown)";
                writeChunk("[function_call] " + callName, agentBubble);
            }
            // 関数レスポンスが存在するかどうかを確認
            if (success.function_responses && success.function_responses.length > 0) {
                const latestResponse = success.function_responses[success.function_responses.length - 1];
                const responseName = latestResponse && latestResponse.name ? latestResponse.name : "(unknown)";
                writeChunk("[function_response] " + responseName, agentBubble);
                // UIウィジェットが存在しない場合に構造化メッセージをレンダリング
                if (!success.render_ui_widgets || success.render_ui_widgets.length === 0) {
                    // 構造化メッセージが存在する場合はレンダリング
                    const data = latestResponse?.response?.structuredContent?.success;
                    if (data) {
                        const elem = document.createElement('div');
                        agentBubble.appendChild(elem);
                        agentchat.render_result_func(elem, data, 200);
                    }
                }
            }
            // UIウィジェットが存在するかどうかを確認
            if (success.render_ui_widgets && success.render_ui_widgets.length > 0) {
                agentchat.create_mcpapps_widgets(success, agentBubble);
            }
            // アーティファクトの差分が存在するかどうかを確認
            if (success.artifact_delta && Object.keys(success.artifact_delta).length > 0) {
                writeChunk("[artifact_delta] updated", agentBubble);
            }
            // アーティファクトが存在するかどうかを確認
            if (success.artifacts && success.artifacts.length > 0) {
                writeChunk("[artifacts] " + success.artifacts.length + " item(s)", agentBubble);
            }
            return;
        }
        if (packet && packet.message) writeChunk(packet.message, agentBubble)
        else if (packet) writeChunk(JSON.stringify(packet), agentBubble);
        return;
    } catch (_e) {
        console.error(_e);
        if (raw && raw.length > 0) {
            writeChunk(raw, agentBubble);
        }
        return;
    }
};
/**
 * MCPアプリのウィジェットを作成します。
 * @param {Object} success 
 * @param {HTMLElement} agentBubble 
 * @returns {HTMLIFrameElement|null}
 */
agentchat.create_mcpapps_widgets = (success, agentBubble) => {
    const widgets = success.render_ui_widgets || [];
    if (!widgets || widgets.length === 0) return null;
    const widget = widgets[0];
    const responses = success.function_responses || [];
    const functionResponse = [...responses].reverse().find((item) => item.name === widget.name)
        || responses[responses.length - 1];
    const toolResult = functionResponse?.response || functionResponse
        || agentView.mcpapps_last_tool_result || null;
    const iframe = document.createElement('iframe');
    iframe.id = widget.id;
    iframe.title = widget.name || 'MCP App';
    iframe.width = '100%';
    iframe.height = '10px';
    iframe.style.border = '0';
    iframe.sandbox = 'allow-scripts allow-forms allow-popups allow-downloads';
    console.log('Setting up MCP App for iframe:', iframe.id, toolResult);
    agentBubble.appendChild(iframe);
    mcpapps_host.setupMCPApp(iframe, {
        serverInfo: {
            mcpserver_name: widget.provider,
            provider: widget.provider,
            resource_uri: widget.uri
        },
        toolResult: toolResult
    });
    iframe.src = `data:text/html;base64,${widget.html}`;
    return iframe;
};
/**
 * 結果データを指定の要素にレンダリングします。
 * @param {HTMLElement} target_elem 
 * @param {Array|Object|string} result 
 * @param {number} res_size 
 * @returns 
 */
agentchat.render_result_func = (target_elem, result, res_size) => {
    if (!result || Array.isArray(result) && result.length<=0) return;
    const mk_table_func = () => {
        const table = document.createElement('table');
        table.className = 'table table-bordered table-hover table-sm';
        const thead = document.createElement('thead');
        const tr = document.createElement('tr');
        thead.appendChild(tr);
        table.appendChild(thead);
        const tbody = document.createElement('tbody');
        table.appendChild(tbody);
        return table;
    }
    const table = mk_table_func();
    target_elem.append(table);
    // list型の結果をテーブルに変換
    const list2table = (data, table_head, table_body) => {
        data.forEach((row, i) => {
            if (!row) return;
            if(typeof row == "object" && row['success'] && typeof row['success'] == "object" && !Array.isArray(row['success'])){
                dict2table(row['success'], i==0?table_head:null, table_body, row['output_image']);
                return;
            }
            if(typeof row == 'string' || row instanceof String){
                const tr = document.createElement('tr');
                table_body.appendChild(tr);
                const td = document.createElement('td');
                td.textContent = agentchat.cell_chop(row, res_size);
                tr.appendChild(td);
                return;
            }
            if(Array.isArray(row) && row.length > 0 && typeof row[0] != "object"){
                const tr = document.createElement('tr');
                table_body.appendChild(tr);
                val = agentchat.cell_chop(JSON.stringify(row), res_size);
                const td = document.createElement('td');
                td.textContent = val;
                tr.appendChild(td);
                return;
            }
            const tr = document.createElement('tr');
            table_body.appendChild(tr);
            Object.keys(row).forEach(key => {
                const val = row[key];
                if(i==0) {
                    const th = document.createElement('th');
                    th.className = 'th';
                    th.scope = 'col';
                    th.textContent = key;
                    table_head.appendChild(th);
                }
                if(val && val['success'] && Array.isArray(val['success'])){
                    const tbl = mk_table_func()
                    const td = document.createElement('td');
                    td.appendChild(tbl);
                    tr.appendChild(td);
                    list2table(val['success'], tbl.querySelector('thead'), tbl.querySelector('tbody'));
                }
                else if(val && val['success'] && typeof val['success'] == "object"){
                    const tbl = mk_table_func()
                    const td = document.createElement('td');
                    td.appendChild(tbl);
                    tr.appendChild(td);
                    dict2table(val['success'], tbl.querySelector('thead'), tbl.querySelector('tbody'));
                }
                else if(val && !Array.isArray(val) && typeof val == "object"){
                    const tbl = mk_table_func()
                    const td = document.createElement('td');
                    td.appendChild(tbl);
                    tr.appendChild(td);
                    dict2table(val, tbl.querySelector('thead'), tbl.querySelector('tbody'));
                }
                else if(val && Array.isArray(val) && val.length > 0 && typeof val[0] == "object"){
                    const tbl = mk_table_func()
                    const td = document.createElement('td');
                    td.appendChild(tbl);
                    tr.appendChild(td);
                    list2table(val, tbl.querySelector('thead'), tbl.querySelector('tbody'));
                }
                else{
                    const td = document.createElement('td');
                    td.textContent = agentchat.cell_chop(val, res_size);
                    tr.appendChild(td);
                }
            });
        });
    }
    // dict型の結果をテーブルに変換
    const dict2table = (data, table_head, table_body, output_image) => {
        const tr = document.createElement('tr');
        if(output_image){
            if(table_head){
                const th = document.createElement('th');
                th.className = 'th';
                th.scope = 'col';
                th.textContent = 'output_image';
                table_head.appendChild(th);
            }
            const img = document.createElement('img');
            img.className = 'img-thumbnail';
            img.src = `data:image/png;base64,${output_image}`;
            img.style.width = '100px';
            img.style.height = 'auto';
            const anchor = document.createElement('a');
            anchor.href = `data:image/jpeg;base64,${output_image}`;
            anchor.setAttribute('data-lightbox', 'output_image');
            anchor.appendChild(img);
            const td = document.createElement('td');
            td.appendChild(anchor);
            tr.appendChild(td);
        }
        table_body.appendChild(tr);
        Object.keys(data).forEach(key => {
            let val = data[key];
            if(table_head){
                const th = document.createElement('th');
                th.className = 'th';
                th.scope = 'col';
                th.textContent = key;
                table_head.appendChild(th);
            }
            if (val) {
                if(Array.isArray(val)){
                    if(val.length > 0 && typeof val[0] == "object"){
                        const tbl = mk_table_func()
                        const td = document.createElement('td');
                        td.appendChild(tbl);
                        list2table(val, tbl.querySelector('thead'), tbl.querySelector('tbody'));
                        val = td.innerHTML;
                    } else {
                        val = agentchat.cell_chop(JSON.stringify(val), res_size);
                    }
                }
                else if (typeof val == "object") {
                    const tbl = mk_table_func()
                    const td = document.createElement('td');
                    td.appendChild(tbl);
                    dict2table(val, tbl.querySelector('thead'), tbl.querySelector('tbody'));
                    val = td.innerHTML;
                }
                else if (typeof val === 'string' || val instanceof String) {
                    val = agentchat.cell_chop(val, (key=='warn'||key=='error'?-1:res_size));
                }
            }
            const td = document.createElement('td');
            td.style.overflowWrap = 'break-word';
            td.style.wordBreak = 'break-all';
            td.innerHTML = val;
            tr.appendChild(td);
        });
    }
    const table_head = table.querySelector('thead tr')
    const table_body = table.querySelector('tbody')
    // 結果をテーブルに変換
    if(result['success'] && Array.isArray(result['success'])){
        list2table(result['success'], table_head, table_body);
    }
    else if(result['success'] && typeof result['success'] == "object"){
        dict2table(result['success'], table_head, table_body, result['output_image']);
    }
    else if(Array.isArray(result)){
        list2table(result, table_head, table_body);
    }
    else if(typeof result === "string" || result instanceof String){
        target_elem.innerHTML = result;
    }
    else {
        dict2table(result, table_head, table_body);
    }
}
/**
 * 指定された文字列を指定の長さで切り取ります。
 * @param {string} val 
 * @param {number} res_size 
 * @returns {string} 短く切り取られた文字列
 */
agentchat.cell_chop = (val, res_size) => {
    val = `${val || ''}`;
    res_size = res_size ? res_size : 150;
    if(val && res_size>0 && val.length > res_size){
        return `${val.substring(0, res_size)}...`;
    }
    return val;
}
window.addEventListener("DOMContentLoaded", agentchat.init);
