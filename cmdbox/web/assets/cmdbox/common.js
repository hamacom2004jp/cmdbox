const cmdbox = {}
/**
 * ダークモード切替
 * @param {bool} dark_mode 
 */
cmdbox.change_dark_mode = (dark_mode) => {
    const html = $('html');
    if(dark_mode) html.attr('data-bs-theme','dark');
    else if(html.attr('data-bs-theme')=='dark') html.removeAttr('data-bs-theme');
    else html.attr('data-bs-theme','dark');
    $('body').css('background-color', '');
};
cmdbox.change_color_mode = async (color_mode=undefined, nosignin=false) => {
    const html = $('html');
    $('body').removeClass('noflash');
    const select_elem = $('.change_color_mode');
    select_elem.off('change').on('change', (event) => {
        cmdbox.change_color_mode($(event.target).val());
    });
    select_elem.html('');
    select_elem.append('<option value="dark" selected>Dark</option>');
    select_elem.append('<option value="midnight">Midnight</option>');
    select_elem.append('<option value="deepsea">Deepsea</option>');
    select_elem.append('<option value="verdant">Verdant</option>');
    select_elem.append('<option value="bumblebee">Bumblebee</option>');
    select_elem.append('<option value="crimson">Crimson</option>');
    select_elem.append('<option value="light">Light</option>');
    select_elem.append('<option value="spaceship">Spaceship</option>');
    select_elem.append('<option value="peach">Peach</option>');
    select_elem.append('<option value="hydrangea">Hydrangea</option>');
    select_elem.append('<option value="coffeeshop">Coffeeshop</option>');
    select_elem.append('<option value="darkheroine">DarkHeroine</option>');
    // color_mode = !color_mode ? localStorage.getItem('color_mode') : color_mode;
    if (!color_mode) {
        if (!nosignin) {
            const res = await cmdbox.load_user_data('color_mode', 'color_mode');
            if (res && res.success) color_mode = res.success;
        }
        else {
            color_mode = localStorage.getItem('color_mode');
        }
    }
    color_mode = color_mode || 'dark';
    html.attr('data-bs-theme', color_mode);
    if (!nosignin) await cmdbox.save_user_data('color_mode', 'color_mode', color_mode);
    else localStorage.setItem('color_mode', color_mode);
    if (color_mode) {
        const elem = $('.change_color_mode');
        elem.val(color_mode);
        elem.css('background-color', 'var(--bs-body-bg)');
        elem.css('color', 'var(--bs-body-color)');
    }
    $('body').css('background-color', '');
};
/**
 * ローディング表示
 */
cmdbox.show_loading = async (target=null, msg='') => {
    if (!target) {
        const elem = $('#loading');
        elem.removeClass('d-none');
        return;
    }
    $(`<span class="spinner-loading me-2">${msg}</span>`).appendTo(target);
    $('<div class="spinner-grow spinner-grow-sm" role="status"><span class="visually-hidden">Loading...</span></div>').appendTo(target);
    await cmdbox.sleep(100);
    $('<div class="spinner-grow spinner-grow-sm" role="status"><span class="visually-hidden">Loading...</span></div>').appendTo(target);
    await cmdbox.sleep(100);
    $('<div class="spinner-grow spinner-grow-sm" role="status"><span class="visually-hidden">Loading...</span></div>').appendTo(target);
};
cmdbox.sleep = (time) => new Promise((r) => setTimeout(r, time));
/**
 * ローディング非表示
 */
cmdbox.hide_loading = (target=null) => {
    if (!target) {
        const elem = $('#loading');
        elem.addClass('d-none');
        const progress = $('#progress');
        progress.addClass('d-none');
        return;
    }
    target.find('.spinner-loading').remove();
    target.find('.spinner-grow').remove();
};
/**
 * テキストデータかどうか判定
 * @param {number[]} array - バイト配列
 * @returns {bool} - テキストデータかどうか
 */
cmdbox.is_text = (array) => {
    const textChars = [7, 8, 9, 10, 12, 13, 27, ...cmdbox.range(0x20, 0xff, 1)];
    return array.every(e => textChars.includes(e));
};
/**
 * Dateオブジェクトを日付文字列に変換
 * @param {Date} date - Dateオブジェクト
 * @returns {string} - 日付文字列
 */
cmdbox.toDateStr = (date) => {
    return date.toLocaleDateString('ja-JP', {
        year:'numeric', month:'2-digit', day:'2-digit', hour:'2-digit', minute:'2-digit', second:'2-digit'
    });
};
/**
 * 指定された範囲の数値の配列を生成する
 * @param {number} start - 開始値
 * @param {number} stop - 終了値
 * @param {number} step - ステップ数
 * @returns {number[]} - 生成された数値の配列
 */
cmdbox.range = (start, stop, step) => {
    return Array.from({ length: (stop - start) / step + 1 }, (_, i) => start + i * step);
};
/**
 * 指定されたHTML文字列をサニタイズする
 * @param {string} html - サニタイズするHTML文字列
 * @param {object} config - DOMPurifyの設定オブジェクト
 * @returns {string} - サニタイズされたHTML文字列
 */
cmdbox.sanitize_html = (html, config={}) => {
    if (!DOMPurify || typeof DOMPurify.sanitize !== 'function') {
        throw new Error('DOMPurify is not available');
    }
    config = {
        FORBID_TAGS: ['style', 'form', 'input', 'button', 'select', 'textarea', 'option'],
        ...config
    };
    try {
        return DOMPurify.sanitize(html, config);
    } catch (e) {
        return html;
    }
};
/**
 * 確認メッセージ表示
 * @param {object} res - レスポンス
 * @param {boolean} i18n - 翻訳を有効にするかどうか
 * @param {boolean} nosave - 翻訳メッセージを保存しないかどうか
 */
cmdbox.confirm = (res, i18n=false, nosave=false) => {
    return cmdbox.message(res, i18n, nosave, false, true);
};
/**
 * プロンプトメッセージ表示
 * @param {object} res - レスポンス
 * @param {boolean} i18n - 翻訳を有効にするかどうか
 * @param {boolean} nosave - 翻訳メッセージを保存しないかどうか
 * @param {Array<string>} enable_prompt - プロンプトを有効にする場合の入力タイプのリスト
 * @param {Array<string>} prompt_placeholders - プロンプトの入力欄に表示するプレースホルダーのリスト
 * @param {Array<string>} prompt_default_values - プロンプトの入力欄のデフォルト値のリスト
 * @param {number} prompt_col_width - プロンプトの入力欄のカラム幅（1〜12）
 * @returns {Promise<string|Array<string>|boolean|null>} - 入力された値、またはキャンセルされた場合はnull
 */
cmdbox.prompt = (res, i18n=false, nosave=false,
                 enable_prompt=['text'], prompt_placeholders=[], prompt_default_values=[], prompt_col_width=0) => {
    return cmdbox.message(res, i18n, nosave, false, false,
                          enable_prompt, prompt_placeholders, prompt_default_values, prompt_col_width);
};
/**
 * アラートメッセージ表示
 * @param {object} res - レスポンス
 * @param {boolean} i18n - 翻訳を有効にするかどうか
 * @param {boolean} nosave - 翻訳メッセージを保存しないかどうか
 * @param {boolean} enable_closebot - 閉じるボタンを有効にするかどうか
 * @param {boolean} enable_confirm - 確認ダイアログを有効にするかどうか（このオプションが有効な場合、enable_closebotは無効になります）
 * @param {Array<string>} prompt_types - プロンプトを有効にする場合の入力タイプのリスト
 * @param {Array<string>} prompt_placeholders - プロンプトの入力欄に表示するプレースホルダーのリスト
 * @param {Array<string>} prompt_default_values - プロンプトの入力欄のデフォルト値のリスト
 * @param {number} prompt_col_width - プロンプトの入力欄のカラム幅（1〜12）
 * @returns {Promise<string|Array<string>|boolean|null>} - 入力された値、またはキャンセルされた場合はnull
 */
cmdbox.message = (res, i18n=false, nosave=false, enable_closebot=true, enable_confirm=false,
                  prompt_types=[], prompt_placeholders=[], prompt_default_values=[], prompt_col_width=0) => {
    return new Promise((resolve) => {
        if (typeof res === 'object') {
            if (typeof res.success === 'string') res = res.success;
            else if (typeof res.warn === 'string') res = res.warn;
            else if (typeof res.error === 'string') res = res.error;
            else if (typeof res.info === 'string') res = res.info;
        }
        const msg = JSON.stringify(res).replace(/\\n/g, '\n').replace(/\\/g, '').replace(/^"|"$/g, '').replace(/\\t/g, '&emsp;');
        const modal = $(`<div class="modal fade" tabindex="-1" style="z-index:5000;">
            <div class="modal-dialog">
                <form class="modal-content novalidate">
                    <div class="modal-header doc-header">
                        <h5 class="modal-title glow-text-cyan system-font me-auto i18n">Message</h5>
                        <button type="button" class="btn btn-sf-icon btn_window_stack">
                            <i class="fa-regular fa-window-restore"></i>
                        </button>
                        <button type="button" class="btn btn-sf-icon btn_window">
                            <i class="fa-regular fa-window-maximize"></i>
                        </button>
                        <button type="button" class="btn btn-sf-icon" data-bs-dismiss="modal" aria-label="Close">
                            <i class="fas fa-times fa-lg"></i>
                        </button>
                    </div>
                    <div class="modal-body">
                        <textarea class="form-control overflow-auto w-100 h-100" rows="10" style="border:0px;box-shadow:none;resize:none;field-sizing:content;max-height:300px;" readonly>${msg}</textarea>
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-outline-secondary button-close i18n" data-bs-dismiss="modal">Close</button>
                    </div>
                </form>
            </div>
        </div>`);
        if (enable_confirm) {
            modal.find('.modal-footer .btn-outline-secondary').remove();
            const ok_btn = $(`<button type="button" class="btn btn-outline-primary i18n" data-bs-dismiss="modal">OK</button>`);
            const cancel_btn = $(`<button type="button" class="btn btn-outline-secondary i18n" data-bs-dismiss="modal">Cancel</button>`);
            modal.find('.modal-footer').append(cancel_btn).append(ok_btn);
            modal.find('.modal-footer .button-close').hide();
            ok_btn.off('click').on('click', () => {resolve(true);});
            cancel_btn.off('click').on('click', () => {resolve(false);});
        }
        else if (prompt_types && prompt_types.length > 0) {
            const modal_body = modal.find('.modal-body');
            const container = $(`<div class="container-fluid"></div>`).appendTo(modal_body);
            const rows = $(`<div class="row mt-2"></div>`).appendTo(container);
            const ok_btn = $(`<button type="button" class="btn btn-outline-primary i18n" data-bs-dismiss="modal">OK</button>`);
            const cancel_btn = $(`<button type="button" class="btn btn-outline-secondary i18n" data-bs-dismiss="modal">Cancel</button>`);
            modal.find('.modal-footer').append(cancel_btn).append(ok_btn);
            modal.find('.modal-footer .button-close').hide();
            const inputs = [];
            const prompt_count = prompt_types.length;
            prompt_types.forEach((val, idx)=>{
                const placeholder = prompt_placeholders.length>idx && prompt_placeholders[idx] || "Input here..."; 
                const default_value = prompt_default_values.length>idx && prompt_default_values[idx] || "";
                const input = $(`<input type="${val}" class="form-control" placeholder="${placeholder}" value="${default_value}">`);
                const col_width = prompt_count==1?12:(!prompt_col_width?6:prompt_col_width);
                const col = $(`<div class="col-${col_width} px-1"></div>`);
                col.append(input);
                rows.append(col);
                inputs.push(input);
                if (val === 'file') {
                    input.attr('name', 'files');
                    input.before(`<label class="form-label i18n">${placeholder}</label>`);
                }
            });
            ok_btn.off('click').on('click', () => {
                const values = inputs.map(input => input.val()).filter(val => val !== null && val !== '');
                if (prompt_count == 1) return resolve(values[0], inputs[0]);
                resolve([...values, ...inputs]);
            });
            cancel_btn.off('click').on('click', () => {resolve(null);});
            inputs.forEach(input => {
                input.off('keypress').on('keypress', (ev) => {
                    if (ev.which === 13) {
                        const elem = $(ev.currentTarget).parent();
                        if (elem.next().length > 0) {
                            elem.next().find('input').focus();
                            return;
                        }
                        ev.preventDefault();
                        ok_btn.click();
                    }
                });
            });
            modal.on('shown.bs.modal', () => {modal_body.find('input').first().focus();});
        }
        else if (enable_closebot) {
            modal.find('.modal-footer .btn-outline-secondary').on('click', () => {resolve(true);});
            modal.on('shown.bs.modal', () => {
                modal.find('.modal-footer .button-close').focus();
            });
        }
        if (i18n) {
            cmdbox.process_i18n(modal, nosave);
            cmdbox.process_i18n(modal.find('textarea').addClass('i18n').parent(), nosave);
        }
        cmdbox.modal_draggable(modal);
        modal.modal('show');
        modal.on('hidden.bs.modal', () => {modal.remove();});
        cmdbox.hide_loading();
    });
};
cmdbox.modal_draggable = (modal) => {
    modal.find('.modal-dialog').draggable({cursor:'move',cancel:'.modal-body, .modal-footer, button'});
    modal.find('.btn_window_stack').off('click').on('click', (ev) => {
        const modal_dialog = $(ev.currentTarget).parents('.modal-dialog');
        modal_dialog.find('.btn_window_stack').css('margin-left', '0px').hide();
        modal_dialog.find('.btn_window').css('margin-left', 'auto').show();
        modal_dialog.removeClass('modal-fullscreen');
    });
    modal.find('.btn_window').off('click').on('click', (ev) => {
        const modal_dialog = $(ev.currentTarget).parents('.modal-dialog');
        modal_dialog.find('.btn_window_stack').css('margin-left', 'auto').show();
        modal_dialog.find('.btn_window').css('margin-left', '0px').hide();
        modal_dialog.css('top', '').css('left', '').addClass('modal-fullscreen');
    });
    modal.find('.btn_window_stack').css('margin-left', '0px').hide();
    modal.find('.btn_window').css('margin-left', 'auto').show();
};
/**
 * コンテキストパスを取得
 * @returns {string} - コンテキストパス
 */
cmdbox.ctx_path = () => {
    const cur_path = window.location.pathname;
    if (cur_path.indexOf('dosignin') >= 0) {
        return cur_path.slice(0, cur_path.indexOf('dosignin'));
    }
    else if (cur_path.indexOf('signin') >= 0) {
        return cur_path.slice(0, cur_path.indexOf('signin'));
    }
    return '';
}
/**
 * コピーライト表示
 */
cmdbox.copyright = async () => {
    const res = await fetch('copyright', {method: 'GET'});
    if (res.status != 200) cmdbox.message({'error':`${res.status}: ${res.statusText}`}, true, true);
    $('.copyright').text(await res.text());
};
/**
 * バージョン情報取得
 * @returns {object} - バージョン情報
 */
cmdbox.versions = async () => {
    const res = await fetch('versions', {method: 'GET'});
    if (res.status != 200) cmdbox.message({'error':`${res.status}: ${res.statusText}`}, true, true);
    return await res.json();
};
/**
 * appid表示
 * @param {string} sel - セレクタ
 */
cmdbox.appid = async (sel) => {
    const res_title = await fetch(`${cmdbox.ctx_path()}gui/title`, {method: 'GET'});
    if (res_title.status != 200) cmdbox.message({'error':`${res_title.status}: ${res_title.statusText}`}, true, true);
    const title = await res_title.text()
    $(sel).text(title);

    const res_appid = await fetch(`${cmdbox.ctx_path()}gui/appid`, {method: 'GET'});
    if (res_appid.status != 200) cmdbox.message({'error':`${res_appid.status}: ${res_appid.statusText}`}, true, true);
    const appid = await res_appid.text()
    const head = $('head');
    head.append(`<title>${title}</title>`);
    head.append(`<link rel="icon" type="image/x-icon" href="assets/${appid}/favicon.ico">`);
    return appid;
};
/**
 * 指定のセレクタの前要素にロゴアイコンを設定
 * 
 * @param {string} sel - セレクタ
 **/
cmdbox.set_logoicon = async (sel) => {
    const res = await fetch(`${cmdbox.ctx_path()}gui/version_info`, {method: 'GET'});
    if (res.status != 200) cmdbox.message({'error':`${res.status}: ${res.statusText}`}, true, true);
    const verinfos = await res.json();
    for (const v of verinfos) {
        if (!v['thisapp']) continue;
        const img = $(`<img class="icon-logo me-3" src="${v['icon']}" width="40" height="40"/>`);
        img.on('error', (e)=>img.remove());
        $(sel).before(img);
        cmdbox.logoicon_src = v['icon'];
        break;
    }
};
/**
 * サインアウト
 * @param {string} sitepath - サイトパス
 **/
cmdbox.signout = async (sitepath) => {
    if (await cmdbox.confirm('Sign out ok ?', true)) {
        const rand = cmdbox.random_string(8);
        location.href = `dosignout/${sitepath}?r=${rand}`;
    }
};
cmdbox.editapikey = async () => {
    const user = await cmdbox.user_info();
    if (!user) {
        cmdbox.message('user not found', true);
        return;
    }
    const editapikey_modal = $('#editapikey_modal').length?$('#editapikey_modal'):$(`<div id="editapikey_modal" class="modal fade" tabindex="-1" style="display: none;" aria-hidden="true"/>`);
    editapikey_modal.html('');
    const daialog = $(`<div class="modal-dialog modal-lg ui-draggable ui-draggable-handle"/>`).appendTo(editapikey_modal);
    const form = $(`<form id="editapikey_form" class="modal-content novalidate"/>`).appendTo(daialog);
    const header = $(`<div class="modal-header doc-header"/>`).appendTo(form);
    header.append('<h5 class="modal-title glow-text-cyan system-font i18n">Edit ApiKey</h5>');
    header.append('<button type="button" class="btn btn_close p-0 m-0" data-bs-dismiss="modal" aria-label="Close" style="margin-left: 0px;">'
                 +'<svg class="bi bi-x" width="24" height="24" fill="currentColor"><use href="#btn_x"></use></svg>'
                 +'</button>');
    const body = $(`<div class="modal-body"/>`).appendTo(form);
    const row_content = $(`<div class="row row_content"/>`).appendTo(body);
    const table = $(`<table class="table table-bordered table-hover"/>`).appendTo(row_content);
    const thead = $(`<thead><tr/></thead>`).appendTo(table);
    thead.find('tr').append(`<th class="th" scope="col" width="40">-</th>`);
    thead.find('tr').append(`<th class="th i18n" scope="col">apikey name</th>`);
    thead.find('tr').append(`<th class="th i18n" scope="col">key</th>`);
    thead.find('tr').append(`<th class="th i18n" scope="col">expiration</th>`);
    thead.find('tr').append(`<th class="th i18n" scope="col">note</th>`);
    const tbody = $(`<tbody/>`).appendTo(table);
    if (user['apikeys']) {
        Object.keys(user['apikeys']).forEach((name, i) => {
            const tr = $(`<tr/>`).appendTo(tbody);
            $(`<td>${i+1}</td>`).appendTo(tr);
            $(`<td>${name}</td>`).appendTo(tr);
            const td_key = $(`<td><span>********</span></td>`).appendTo(tr);
            // コピー用のボタン
            const td_btn_copy = $(`<button type="button" class="btn btn_copy p-0 ms-1">`
                +`<svg class="bi bi-copy" width="16" height="16" fill="currentColor"><use href="#btn_copy"></use></svg>`
                +`</button>`).appendTo(td_key);
            td_btn_copy.off('click').on('click', (event) => {
                const key = user['apikeys'][name][0];
                if (!key) {
                    cmdbox.message({'error': 'No key available for this apikey.'}, true);
                    return;
                }
                navigator.clipboard.writeText(key).then(() => {
                    cmdbox.message({'success': 'Key copied to clipboard.'}, true);
                }).catch((err) => {
                    cmdbox.message({'error': `Failed to copy key: ${err}`}, true);
                });
            });
            // ダウンロードボタン
            const td_btn_download = $(`<a type="button" class="btn btn_download p-0 m-0">`
                +`<svg class="bi bi-download" width="16" height="16" fill="currentColor"><use href="#btn_download"></use></svg>`
                +`</a>`).appendTo(td_key);
            const blob = new Blob([user['apikeys'][name][0]], {"type":"text/plain"});
            const download_url = (window.URL || window.webkitURL).createObjectURL(blob);
            td_btn_download.attr('href', download_url).attr('download', `${name}.txt`);
            // 有効期限とメモ
            const exp = user['apikeys'][name][1];
            if (exp) $(`<td>${exp}</td>`).appendTo(tr);
            else $(`<td>-</td>`).appendTo(tr);
            const note = user['apikeys'][name][2];
            $(`<td>${note}</td>`).appendTo(tr);
        });
    }
    /*const apikey_names = user['apikeys'] ? Object.keys(user['apikeys']) : [];
    apikey_names.forEach((name, i) => {
        const tr = $(`<tr/>`).appendTo(tbody);
        const td_no = $(`<td>${i+1}</td>`).appendTo(tr);
        const td_name = $(`<td>${name}</td>`).appendTo(tr);
        const exp = user['apikeys'][name];
    });*/
    const footer = $(`<div class="modal-footer"/>`).appendTo(form);
    const delapikey_btn = $(`<button type="button" class="btn btn-outline-danger me-auto i18n">Del apikey</button>`).appendTo(footer);
    $('<button type="button" class="btn btn-outline-secondary i18n" data-bs-dismiss="modal">Close</button>').appendTo(footer);
    delapikey_btn.off('click').on('click', async (event) => {
        const apikey_name = await cmdbox.prompt('Please enter the apikey name.', true);
        if (!apikey_name) return;
        const res = await fetch('gui/apikey/del', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                'uid': user['uid'],
                'name': user['name'],
                'apikey_name': apikey_name
            })
        });
        if (res.status != 200) {
            cmdbox.message({'error':`${res.status}: ${res.statusText}`}, true);
            return;
        }
        cmdbox.hide_loading();
        const data = await res.json();
        if (!data || !data.success) {
            cmdbox.hide_loading();
            cmdbox.message(`Failed to delete API key. ${data.warn || data.error || ''}`, true);
            return;
        }
        await cmdbox.message('The API key was successfully deleted.', true);
        await editapikey_modal.modal('hide');
        window.setTimeout(cmdbox.editapikey, 500);
    });
    const addapikey_btn = $(`<button type="button" class="btn btn-outline-primary i18n">Add apikey</button>`).appendTo(footer);
    addapikey_btn.off('click').on('click', async (event) => {
        const inputs = await cmdbox.prompt('Please enter the apikey name, valid days.', true, false,
                                           ['text', 'number'], ['Enter apikey name', 'Enter valid days'], ['', '30']);
        if (!inputs) return;
        const res = await fetch('gui/apikey/add', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                'uid': user['uid'],
                'name': user['name'],
                'apikey_name': inputs[0],
                'valid_days': inputs[1]
            })
        });
        if (res.status != 200) {
            cmdbox.message({'error':`${res.status}: ${res.statusText}`}, true, true);
            return;
        }
        cmdbox.hide_loading();
        const data = await res.json();
        if (!data || !data.success) {
            cmdbox.hide_loading();
            cmdbox.message(`Failed to add API key. ${data.warn || data.error || ''}`, true);
            return;
        }
        await cmdbox.message('The API key was successfully added.', true);
        await editapikey_modal.modal('hide');
        window.setTimeout(cmdbox.editapikey, 500);
    });
    editapikey_modal.appendTo('body');
    daialog.draggable({cursor:'move',cancel:'.modal-body'});
    cmdbox.process_i18n(editapikey_modal);
    editapikey_modal.modal('show');
};
cmdbox.user_language = null;
cmdbox.getUserLanguage = async () => {
    if (cmdbox.user_language) return cmdbox.user_language;
    const res = await cmdbox.load_user_data('language', 'default');
    let language = 'ja_JP';
    if (res && res.success) language = res.success;
    cmdbox.user_language = language;
    return language;
};
/**
 * ユーザーの言語設定を編集
 */
cmdbox.editUserLanguage = async () => {
    const language = await cmdbox.getUserLanguage();
    const editlang_modal = $('#editlang_modal').length?$('#editlang_modal'):$(`<div id="editlang_modal" class="modal fade" tabindex="-1" style="display: none;" aria-hidden="true"/>`);
    editlang_modal.html('');
    const daialog = $(`<div class="modal-dialog ui-draggable ui-draggable-handle"/>`).appendTo(editlang_modal);
    const form = $(`<form id="editlang_form" class="modal-content novalidate"/>`).appendTo(daialog);
    const header = $(`<div class="modal-header doc-header"/>`).appendTo(form);
    header.append('<h5 class="modal-title glow-text-cyan system-font i18n">Edit Language</h5>');
    header.append('<button type="button" class="btn btn_close p-0 m-0" data-bs-dismiss="modal" aria-label="Close" style="margin-left: 0px;">'
                 +'<svg class="bi bi-x" width="24" height="24" fill="currentColor"><use href="#btn_x"></use></svg>'
                 +'</button>');
    const body = $(`<div class="modal-body"/>`).appendTo(form);
    const row_content = $(`<div class="row row_content"/>`).appendTo(body);
    
    // 言語選択ドロップダウン
    const lang_select = $(`<div class="col-12 mb-3"><div class="input-group">`+
        `<label class="input-group-text i18n">Display Language</label>`+
        `<select class="form-select" name="language"></select></div>`).appendTo(row_content);
    const select_elem = lang_select.find('select');
    select_elem.append('<option class="i18n" value="">Select language</option>');
    cmdbox.language_list().forEach(lang => {
        select_elem.append(`<option value="${lang.code}" ${language === lang.code ? 'selected' : ''}>${lang.code} : ${lang.name}</option>`);
    });
    
    const footer = $(`<div class="modal-footer"/>`).appendTo(form);
    footer.append('<button type="button" class="btn btn-outline-secondary i18n" data-bs-dismiss="modal">Close</button>');
    const save_btn = $(`<button type="button" class="btn btn-outline-primary i18n">Save</button>`).appendTo(footer);
    
    save_btn.off('click').on('click', async (event) => {
        cmdbox.show_loading();
        const selectedLang = lang_select.find('select').val();
        const result = await cmdbox.save_user_data('language', 'default', selectedLang);
        cmdbox.user_language = selectedLang;
        cmdbox.message(result, true, true);
        cmdbox.process_i18n();
        cmdbox.hide_loading();
        editlang_modal.modal('hide');
    });
    editlang_modal.appendTo('body');
    daialog.draggable({cursor:'move',cancel:'.modal-body'});
    cmdbox.process_i18n(editlang_modal);
    editlang_modal.modal('show');
};
/**
 * 言語リストを取得
 * @returns {Array} 言語リスト
 */
cmdbox.language_list = () => {
    return [
        {code: 'ja_JP', name: '日本語'},
        {code: 'en_US', name: 'English'},
        {code: 'zh_CN', name: '简体中文'},
        {code: 'zh_TW', name: '繁體中文'},
        {code: 'ko_KR', name: '한국어'},
        {code: 'fr_FR', name: 'Français'},
        {code: 'it_IT', name: 'Italiano'},
    ];
};
/**
 * 現在のユーザーのパスワード変更
 */
cmdbox.passchange = async () => {
    const user = await cmdbox.user_info();
    if (!user) {
        cmdbox.message('user not found', true);
        return;
    }
    if (user['hash']=='oauth2') {
        cmdbox.message('This account is an OAuth2 account and cannot be changed.', true);
        return;
    }
    if (user['hash']=='saml') {
        cmdbox.message('This account is an SAML account and cannot be changed.', true);
        return;
    }
    const chpass_modal = $('#chpass_modal').length?$('#chpass_modal'):$(`<div id="chpass_modal" class="modal fade" tabindex="-1" style="display: none;" aria-hidden="true"/>`);
    chpass_modal.html('');
    const daialog = $(`<div class="modal-dialog ui-draggable ui-draggable-handle"/>`).appendTo(chpass_modal);
    const form = $(`<form id="chpass_form" class="modal-content novalidate"/>`).appendTo(daialog);
    const header = $(`<div class="modal-header doc-header"/>`).appendTo(form);
    header.append('<h5 class="modal-title glow-text-cyan system-font i18n">Change Password</h5>');
    header.append('<button type="button" class="btn btn_close p-0 m-0" data-bs-dismiss="modal" aria-label="Close" style="margin-left: 0px;">'
                 +'<svg class="bi bi-x" width="24" height="24" fill="currentColor"><use href="#btn_x"></use></svg>'
                 +'</button>');
    const body = $(`<div class="modal-body"/>`).appendTo(form);
    const row_content = $(`<div class="row row_content"/>`).appendTo(body);
    const crrent_pass = $(`<div class="col-12 mb-3"><div class="input-group">`+
        `<label class="input-group-text i18n">Current Password</label>`+
        `<input type="password" class="form-control" name="password"/>`+
        `<button class="btn btn-secondary eye_buton" type="button"><svg width="16" height="16" fill="currentColor" class="bi bi-eye" viewBox="0 0 16 16"><use href="#svg_eyeslash_btn"></use></svg></button>`+
        `</div>`).appendTo(row_content);
    crrent_pass.find('.eye_buton').off('click').on('click', () => {
        const input = crrent_pass.find('input');
        const btn = crrent_pass.find('.eye_buton');
        if (input.attr('type') == 'password') {
            input.attr('type', 'text');
            btn.find('use').attr('href', '#svg_eye_btn');
        } else {
            input.attr('type', 'password');
            btn.find('use').attr('href', '#svg_eyeslash_btn');
        }
    });
    const new_pass = $(`<div class="col-12 mb-3"><div class="input-group">`+
        `<label class="input-group-text i18n">New Password</label>`+
        `<input type="password" class="form-control" name="new_password"/>`+
        `<button class="btn btn-secondary gen_buton" type="button"><svg width="16" height="16" fill="currentColor" class="bi bi-magic" viewBox="0 0 16 16"><use href="#svg_magic_btn"></use></svg></button>`+
        `<button class="btn btn-secondary eye_buton" type="button"><svg width="16" height="16" fill="currentColor" class="bi bi-eye" viewBox="0 0 16 16"><use href="#svg_eyeslash_btn"></use></svg></button>`+
        `</div>`).appendTo(row_content);
    new_pass.find('.eye_buton').off('click').on('click', () => {
        const input = new_pass.find('input');
        const btn = new_pass.find('.eye_buton');
        if (input.attr('type') == 'password') {
            input.attr('type', 'text');
            btn.find('use').attr('href', '#svg_eye_btn');
        } else {
            input.attr('type', 'password');
            btn.find('use').attr('href', '#svg_eyeslash_btn');
        }
    });
    const confirm_pass = $(`<div class="col-12 mb-3"><div class="input-group">`+
        `<label class="input-group-text i18n">Confirm Password</label>`+
        `<input type="password" class="form-control" name="confirm_password"/>`+
        `<button class="btn btn-secondary eye_buton" type="button"><svg width="16" height="16" fill="currentColor" class="bi bi-eye" viewBox="0 0 16 16"><use href="#svg_eyeslash_btn"></use></svg></button>`+
        `</div>`).appendTo(row_content);
    confirm_pass.find('.eye_buton').off('click').on('click', () => {
        const input = confirm_pass.find('input');
        const btn = confirm_pass.find('.eye_buton');
        if (input.attr('type') == 'password') {
            input.attr('type', 'text');
            btn.find('use').attr('href', '#svg_eye_btn');
        } else {
            input.attr('type', 'password');
            btn.find('use').attr('href', '#svg_eyeslash_btn');
        }
    });
    new_pass.find('.gen_buton').off('click').on('click', () => {
        const newinput = new_pass.find('input');
        const confinput = confirm_pass.find('input');
        cmdbox.genpass().then((pass) => {
        if (!pass || pass.length == 0) return;
            newinput.val(pass[0]['password']);
            confinput.val(pass[0]['password']);
        });
    });
    const footer = $(`<div class="modal-footer"/>`).appendTo(form);
    footer.append('<button type="button" class="btn btn-outline-secondary i18n" data-bs-dismiss="modal">Close</button>');
    const change = $(`<button type="button" class="btn btn-outline-success i18n">Change</button>`).appendTo(footer);
    change.off('click').on('click', async (event) => {
        cmdbox.show_loading();
        const res = await fetch('password/change', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                'user_name': user['name'],
                'password': crrent_pass.find('input').val(),
                'new_password': new_pass.find('input').val(),
                'confirm_password': confirm_pass.find('input').val()
            })
        });
        cmdbox.hide_loading();
        cmdbox.message(await res.json(), true, true);
    });
    chpass_modal.appendTo('body');
    daialog.draggable({cursor:'move',cancel:'.modal-body'});
    cmdbox.process_i18n(chpass_modal);
    chpass_modal.modal('show');
};
/**
 * TOTP（多要素認証）登録画面
 */
cmdbox.totpRegister = async () => {
    const user = await cmdbox.user_info();
    if (!user) {
        cmdbox.message('user not found', true);
        return;
    }

    // TOTP情報を読み込んで登録済みかどうかを確認
    cmdbox.show_loading();
    let totpInfo = null;
    try {
        const result = await cmdbox.sv_exec_cmd({
            'mode': 'web',
            'cmd': 'totp_load',
            'user_name': user['name']
        });
        if (result && result.success && result.success.data) {
            totpInfo = result.success.data;
        }
    } catch (e) {
        console.log('Two-Factor Auth is not configured yet');
    }
    cmdbox.hide_loading();

    // モーダル作成
    const totp_modal = $('#totp_modal').length ? $('#totp_modal') : $(`<div id="totp_modal" class="modal fade" tabindex="-1" style="display: none;" aria-hidden="true"/>`);
    totp_modal.html('');
    const daialog = $(`<div class="modal-dialog ui-draggable ui-draggable-handle" style="max-width: 600px;"/>`).appendTo(totp_modal);
    const form = $(`<form id="totp_form" class="modal-content novalidate"/>`).appendTo(daialog);

    const header = $(`<div class="modal-header doc-header"/>`).appendTo(form);
    header.append('<h5 class="modal-title glow-text-cyan system-font i18n">Two-Factor Authentication (TOTP)</h5>');
    header.append('<button type="button" class="btn btn_close p-0 m-0" data-bs-dismiss="modal" aria-label="Close" style="margin-left: 0px;">'
                 +'<svg class="bi bi-x" width="24" height="24" fill="currentColor"><use href="#btn_x"></use></svg>'
                 +'</button>');

    const body = $(`<div class="modal-body"/>`).appendTo(form);
    const row_content = $(`<div class="row row_content"/>`).appendTo(body);

    // TOTP登録状態を表示
    const statusDiv = $(`<div class="col-12 mb-3 alert i18n"/>`).appendTo(row_content);
    if (totpInfo && totpInfo.verify) {
        statusDiv.addClass('alert-success');
        statusDiv.html('Two-Factor Auth is configured and verified');
    } else if (totpInfo) {
        statusDiv.addClass('alert-warning');
        statusDiv.html('Two-Factor Auth is configured but not verified');
    } else {
        statusDiv.addClass('alert-info');
        statusDiv.html('Two-Factor Auth is not configured yet');
    }

    // QRコード表示エリア
    const qrcodeDiv = $(`<div class="col-12 mb-3 text-center" id="qrcode_area" style="display: none;"/>`).appendTo(row_content);
    const qrcodeImg = $(`<img id="qrcode_img" style="max-width: 300px; border: 1px solid #ccc; padding: 10px;"/>`).appendTo(qrcodeDiv);
    // コード検証状態表示
    const verifyStatusDiv = $(`<div class="col-12 mb-3" id="verify_status" style="display: none;"/>`).appendTo(row_content);
    // フッター作成
    const footer = $(`<div class="modal-footer"/>`).appendTo(form);
    // 削除ボタン（TOTP登録済みの場合のみ表示）
    const deleteBtn = $(`<button type="button" class="btn btn-outline-danger me-auto i18n" id="delete_btn" ${totpInfo ? '' : 'style="display: none;"'}>
        Delete Auth
    </button>`).appendTo(footer);
    // 閉じるボタン
    footer.append('<button type="button" class="btn btn-outline-secondary i18n" data-bs-dismiss="modal">Close</button>');
    // 登録/再登録ボタン
    const registerBtn = $(`<button type="button" class="btn btn-outline-primary i18n" id="register_btn">
        ${totpInfo && totpInfo.verify ? 'Re-register Auth' : 'Register Auth'}
    </button>`).appendTo(footer);
    // コード入力ボタン（QRコード表示時のみ表示）
    const codeInputBtn = $(`<button type="button" class="btn btn-outline-success i18n" id="code_input_btn" style="display: none;">
        Verify Code
    </button>`).appendTo(footer);

    // 登録ボタン押下時の処理
    registerBtn.off('click').on('click', async () => {
        const input_password = await cmdbox.prompt('Please enter your current password', true, false, ['password']);
        if (!input_password) return;
        // totp_saveコマンドを実行
        cmdbox.show_loading();
        try {
            const result = await cmdbox.sv_exec_cmd({
                'mode': 'web',
                'cmd': 'totp_save',
                'user_name': user['name'],
                'user_pass': input_password
            });
            cmdbox.hide_loading();
            if (result && result.success && result.success.data) {
                const qrData = result.success.data;
                qrcodeImg.attr('src', qrData.qr);
                qrcodeDiv.show();
                codeInputBtn.show();
                registerBtn.hide();
                deleteBtn.hide();
                statusDiv.removeClass('alert-success alert-warning alert-info');
                statusDiv.addClass('alert-warning').html('Please verify the code from your authenticator app');
                await cmdbox.process_i18n(row_content);
            } else if (result && result.warn) {
                cmdbox.message(result.warn, true);
            } else {
                cmdbox.message(result, true);
            }
        } catch (e) {
            cmdbox.hide_loading();
            cmdbox.message(e.message, true);
        }
    });

    // コード入力ボタン押下時の処理
    codeInputBtn.off('click').on('click', async () => {
        const input_code = await cmdbox.prompt('Please enter current code', true, false, ['text']);
        if (!input_code) return;
        // totp_validコマンドを実行
        cmdbox.show_loading();
        try {
            const result = await cmdbox.sv_exec_cmd({
                'mode': 'web',
                'cmd': 'totp_valid',
                'user_name': user['name'],
                'totp_code': input_code
            });
            cmdbox.hide_loading();
            if (result && result.success) {
                statusDiv.removeClass('alert-success alert-warning alert-info');
                statusDiv.addClass('alert-success').html('Two-Factor Auth is configured and verified');
                qrcodeDiv.hide();
                codeInputBtn.hide();
                registerBtn.show();
                registerBtn.text('Re-register Auth');
                deleteBtn.show();
                cmdbox.message('Verification successful!', true);
                await cmdbox.process_i18n(row_content);
                totp_modal.modal('hide');
            } else if (result && result.warn) {
                cmdbox.message(result.warn, true);
            } else {
                cmdbox.message(result, true);
            }
        } catch (e) {
            cmdbox.hide_loading();
            cmdbox.message(e.message, true);
        }
    });

    // 削除ボタン押下時の処理
    deleteBtn.off('click').on('click', async () => {
        const input_password = await cmdbox.prompt('Please enter your current password to delete Two-Factor Auth', true, false, ['password']);
        if (!input_password) return;
        // totp_delコマンドを実行
        cmdbox.show_loading();
        try {
            const result = await cmdbox.sv_exec_cmd({
                'mode': 'web',
                'cmd': 'totp_del',
                'user_name': user['name'],
                'user_pass': input_password
            });
            cmdbox.hide_loading();
            if (result && result.success) {
                statusDiv.removeClass('alert-success alert-warning alert-info');
                statusDiv.addClass('alert-info').html('Two-Factor Auth is not configured yet');
                qrcodeDiv.hide();
                codeInputBtn.hide();
                deleteBtn.hide();
                registerBtn.show();
                registerBtn.text('Register Auth');
                cmdbox.message('Two-Factor Auth deleted successfully!', true);
                await cmdbox.process_i18n(row_content);
                totp_modal.modal('hide');
            } else if (result && result.warn) {
                cmdbox.message(result.warn, true);
            } else {
                cmdbox.message(result, true);
            }
        } catch (e) {
            cmdbox.hide_loading();
            cmdbox.message(e.message, true);
        }
    });
    totp_modal.appendTo('body');
    daialog.draggable({cursor:'move', cancel:'.modal-body'});
    totp_modal.modal('show');
    await cmdbox.process_i18n(totp_modal);
};
/**
 * ユーザーアイコン設定
 */
cmdbox.userIconChange = async () => {
    const currentIcon = await cmdbox.load_user_icon();
    const modal = $(`<div class="modal fade" tabindex="-1"/>`);
    const dialog = $(`<div class="modal-dialog" role="document"><div class="modal-content"/></div>`).appendTo(modal);
    const content = dialog.find('.modal-content');
    const header = $(`<div class="modal-header"/>`).appendTo(content);
    header.append('<h5 class="modal-title i18n">Change User Icon</h5>');
    header.append('<button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>');
    const body = $(`<div class="modal-body"/>`).appendTo(content);
    // Canvas プレビューエリア（最初に配置）
    const canvasDiv = $(`<div class="mb-3"/>`).appendTo(body);
    const canvasContainer = $(`<div class="user-icon-preview"/>`).appendTo(canvasDiv);
    const canvas = $(`<canvas id="icon-canvas" style="cursor: grab;"/>`).appendTo(canvasContainer)[0];
    // ファイルアップロード
    const uploadDiv = $(`<div class="text-end"/>`).appendTo(body);
    const fileInput = $(`<input type="file" class="form-control" accept="image/*" id="icon-file-input"/>`).appendTo(uploadDiv);
    const fileInfo = $(`<small class="form-text text-muted i18n">Max image size: 1 MB.</small>`).appendTo(uploadDiv);
    let uploadedImage = null;
    let canvasContext = canvas.getContext('2d');
    let offsetX = 0;
    let offsetY = 0;
    let scale = 1;
    let isDrawing = false;
    let startX = 0;
    let startY = 0;
    const drawCanvas = () => {
        const containerWidth = canvasContainer.width();
        const containerHeight = canvasContainer.height();
        const size = Math.min(containerWidth, containerHeight) - 20;
        canvas.width = containerWidth;
        canvas.height = containerHeight;
        // 円形マスク用のPath
        canvasContext.save();
        canvasContext.beginPath();
        canvasContext.arc(canvas.width / 2, canvas.height / 2, size / 2, 0, Math.PI * 2);
        canvasContext.clip();
        if (uploadedImage) {
            // 画像を描画
            const imgWidth = uploadedImage.width;
            const imgHeight = uploadedImage.height;
            const imgRatio = imgWidth / imgHeight;
            let drawWidth = size * scale;
            let drawHeight = (size / imgRatio) * scale;
            if (imgRatio > 1) {
                drawHeight = size * scale;
                drawWidth = (size * imgRatio) * scale;
            }
            const centerX = canvas.width / 2;
            const centerY = canvas.height / 2;
            canvasContext.drawImage(
                uploadedImage,
                centerX - drawWidth / 2 + offsetX,
                centerY - drawHeight / 2 + offsetY,
                drawWidth,
                drawHeight
            );
        }
        canvasContext.restore();
        // 円形の枠線
        canvasContext.strokeStyle = 'var(--bs-modal-border-color)';
        canvasContext.lineWidth = 2;
        canvasContext.beginPath();
        canvasContext.arc(canvas.width / 2, canvas.height / 2, size / 2, 0, Math.PI * 2);
        canvasContext.stroke();
    };
    fileInput.off('change').on('change', async () => {
        const file = fileInput[0].files[0];
        if (!file) return;
        // ファイルサイズチェック（1MBまで）
        if (file.size > 1024 * 1024) {
            cmdbox.message({'error': 'File size exceeds 1 MB limit'}, true, true);
            fileInput.val('');
            return;
        }
        cmdbox.show_loading();
        try {
            const reader = new FileReader();
            reader.onload = (e) => {
                const img = new Image();
                img.onload = () => {
                    uploadedImage = img;
                    offsetX = 0;
                    offsetY = 0;
                    scale = 1;
                    drawCanvas();
                    cmdbox.hide_loading();
                };
                img.src = e.target.result;
            };
            reader.readAsDataURL(file);
        } catch (e) {
            cmdbox.hide_loading();
            cmdbox.message({'error': `Failed to load image: ${e}`}, true, true);
        }
    });
    // ドラッグ操作
    $(canvas).off('mousedown.icon').on('mousedown.icon', (e) => {
        if (!uploadedImage) return;
        isDrawing = true;
        startX = e.clientX;
        startY = e.clientY;
        $(canvas).css('cursor', 'grabbing');
    });
    $(document).off('mousemove.icon').on('mousemove.icon', (e) => {
        if (!isDrawing || !uploadedImage) return;
        const deltaX = e.clientX - startX;
        const deltaY = e.clientY - startY;
        offsetX += deltaX;
        offsetY += deltaY;
        startX = e.clientX;
        startY = e.clientY;
        drawCanvas();
    });
    $(document).off('mouseup.icon').on('mouseup.icon', () => {
        isDrawing = false;
        $(canvas).css('cursor', 'grab');
    });
    // ホイールズーム操作
    $(canvas).off('wheel.icon').on('wheel.icon', (e) => {
        if (!uploadedImage) return;
        e.preventDefault();
        const delta = e.originalEvent.deltaY > 0 ? 0.9 : 1.1;
        scale *= delta;
        scale = Math.max(0.1, Math.min(3, scale)); // スケール範囲: 0.1 ~ 3
        drawCanvas();
    });
    // リサイズ時の再描画
    $(window).off('resize.icon-canvas').on('resize.icon-canvas', drawCanvas);
    const footer = $(`<div class="modal-footer"/>`).appendTo(content);
    // 削除ボタン
    const deleteBtn = $(`<button type="button" class="btn btn-outline-danger i18n me-auto">Delete</button>`).appendTo(footer);
    deleteBtn.off('click').on('click', async () => {
        if (!await cmdbox.confirm('Are you sure you want to delete the user icon?', true)) return;
        cmdbox.show_loading();
        try {
            await cmdbox.delete_user_data('profile', 'icon');
            uploadedImage = null;
            offsetX = 0;
            offsetY = 0;
            scale = 1;
            fileInput.val('');
            drawCanvas();
            $('.user_icon').attr('src', `gui/user_data/icon?r=${cmdbox.random_string(8)}`);
            cmdbox.hide_loading();
            cmdbox.message({'success': 'Icon deleted successfully'}, true, true);
            modal.modal('hide');
        } catch (e) {
            cmdbox.hide_loading();
            cmdbox.message({'error': `Failed to delete icon: ${e}`}, true, true);
        }
    });
    footer.append('<button type="button" class="btn btn-outline-secondary i18n" data-bs-dismiss="modal">Close</button>');
    // 保存ボタン
    const saveBtn = $(`<button type="button" class="btn btn-outline-success i18n">Save</button>`).appendTo(footer);
    saveBtn.off('click').on('click', async () => {
        if (!uploadedImage) {
            cmdbox.message({'error': 'Please select an image file first'}, true, false);
            return;
        }
        cmdbox.show_loading();
        try {
            // キャンバスからBase64を取得
            const resultCanvas = $('<canvas/>')[0];
            const ctx = resultCanvas.getContext('2d');
            const size = 200;
            resultCanvas.width = size;
            resultCanvas.height = size;
            // 円形マスク
            ctx.beginPath();
            ctx.arc(size / 2, size / 2, size / 2, 0, Math.PI * 2);
            ctx.clip();
            // 画像を描画
            const imgWidth = uploadedImage.width;
            const imgHeight = uploadedImage.height;
            const imgRatio = imgWidth / imgHeight;
            let drawWidth = size * scale;
            let drawHeight = (size / imgRatio) * scale;
            if (imgRatio > 1) {
                drawHeight = size * scale;
                drawWidth = (size * imgRatio) * scale;
            }
            ctx.drawImage(
                uploadedImage,
                size / 2 - drawWidth / 2 + offsetX * (size / canvas.width),
                size / 2 - drawHeight / 2 + offsetY * (size / canvas.height),
                drawWidth,
                drawHeight
            );
            const base64 = resultCanvas.toDataURL('image/png');
            await cmdbox.save_user_data('profile', 'icon', base64);
            cmdbox.hide_loading();
            cmdbox.message({'success': 'Icon saved successfully'}, true, true);
            $('.user_icon').attr('src', `gui/user_data/icon?r=${cmdbox.random_string(8)}`);
            modal.modal('hide');
        } catch (e) {
            cmdbox.hide_loading();
            cmdbox.message({'error': `Failed to save icon: ${e}`}, true, true);
        }
    });
    
    modal.on('hidden.bs.modal', () => {
        $(window).off('resize.icon-canvas');
        $(document).off('mousemove.icon mouseup.icon');
        $(canvas).off('mousedown.icon wheel.icon');
    });
    
    // モーダル表示後に既存アイコンを読み込み
    modal.on('shown.bs.modal', () => {
        if (currentIcon) {
            const img = new Image();
            img.onload = () => {
                uploadedImage = img;
                offsetX = 0;
                offsetY = 0;
                scale = 1;
                drawCanvas();
            };
            img.src = currentIcon;
        } else {
            drawCanvas();
        }
    });
    modal.appendTo('body');
    modal.draggable({cursor:'move',cancel:'.modal-body'});
    cmdbox.process_i18n(modal);
    modal.modal('show');
};
cmdbox.init_user_info_menu = async () => {
    try {
        const user = await cmdbox.user_info();
        if (!user) return;
        const user_info_menu = $('.user_info');
        user_info_menu.removeClass('d-none').addClass('d-flex');

        if (!user_info_menu.find('.dropdown-menu .setusericon-menu-item').length) {
            const setusericon_item = $(`<li><a class="dropdown-item setusericon-menu-item i18n" href="#" onclick="cmdbox.userIconChange();">Change User Icon</a></li>`);
            user_info_menu.find('.dropdown-menu').append(setusericon_item);
        }
        if (!user_info_menu.find('.dropdown-menu .changepass-menu-item').length) {
            const changepass_item = $(`<li><a class="dropdown-item changepass-menu-item i18n" href="#" onclick="cmdbox.passchange();">Change Password</a></li>`);
            user_info_menu.find('.dropdown-menu').append(changepass_item);
        }
        const hash = user['hash'];
        if (!user_info_menu.find('.dropdown-menu .changetotp-menu-item').length && hash!='oauth2' && hash!='saml') {
            const changetotp_item = $(`<li><a class="dropdown-item changetotp-menu-item i18n" href="#" onclick="cmdbox.totpRegister();">Change Two-Factor Auth</a></li>`);
            user_info_menu.find('.dropdown-menu').append(changetotp_item);
        }
        if (!user_info_menu.find('.dropdown-menu .edituserlanguage-menu-item').length) {
            const edituserlanguage_item = $(`<li><a class="dropdown-item edituserlanguage-menu-item i18n" href="#" onclick="cmdbox.editUserLanguage();">Change Language</a></li>`);
            user_info_menu.find('.dropdown-menu').append(edituserlanguage_item);
        }
        if (!user_info_menu.find('.dropdown-menu .editapikey-menu-item').length) {
            const editapikey_item = $(`<li><a class="dropdown-item editapikey-menu-item i18n" href="#" onclick="cmdbox.editapikey();">Edit ApiKey</a></li>`);
            user_info_menu.find('.dropdown-menu').append(editapikey_item);
        }
        if (!user_info_menu.find('.dropdown-menu .changecolor-menu-item').length) {
            const changecolor_item = $(`<li><span class="dropdown-item changecolor-menu-item"><span class="i18n">Change Color : </span>`
                + `<select class="d-inline-block change_color_mode"></select>`
                + `</span></li>`);
            user_info_menu.find('.dropdown-menu').append(changecolor_item);
            // カラーモード対応
            cmdbox.change_color_mode();
        }
        if (!user_info_menu.find('.dropdown-menu .signout-menu-item').length) {
            const parts = location.pathname.split('/');
            const sitepath = parts[parts.length-1];
            const signout_item = $(`<li><a class="dropdown-item signout-menu-item i18n" href="#" onclick="cmdbox.signout('${sitepath}');">Sign out</a></li>`);
            user_info_menu.find('.dropdown-menu').append(`<li><hr class="dropdown-divider"></li>`).append(signout_item);
        }
        user_info_menu.find('.user_info_note').html(`<span class="i18n">Groups: </span>${user['groups'].join(', ')}`);
        user_info_menu.find('.username').text(user['name']);
        cmdbox.process_i18n(user_info_menu);
    } catch (e) {
        cmdbox.message({'error': `Failed to initialize user info menu: ${e}`}, true, true);
    }
};
$(()=>{
    // サインアウトメニューを表示
    fetch('usesignout', {method: 'GET'}).then(async res => {
        try {
            if (res.status != 200) cmdbox.message({'error':`${res.status}: ${res.statusText}`}, true, true);
            const json = await res.json();
            const usesignout = json['success']['usesignout'];
            if (!usesignout) return;
            await cmdbox.init_user_info_menu();
        } catch (e) {}
    });
    cmdbox.appid('.navbar-brand');
    const tooltipTriggerList = document.querySelectorAll('[data-bs-toggle="tooltip"]')
    const tooltipList = [...tooltipTriggerList].map(tooltipTriggerEl => new bootstrap.Tooltip(tooltipTriggerEl))
    $('.form-totp').hide();
    $('.form-signin').show();
    // サインイン関連エラーがある場合表示
    if (window.location.search) {
        const params = new URLSearchParams(window.location.search);
        if (params.has('error') || params.has('warn')) {
            const elem = $(`<div class="alert alert-warning alert-dismissible d-block position-absolute start-50 translate-middle-x" role="alert">`).css('z-index', '10000');
            const msgelem = $('<div class="i18n">Sign in faild: The ID or PW is incorrect or the user is not authorized.</div>').appendTo(elem);
            if (params.get('error') == 'noauth') msgelem.text('Sign in faild: No credentials are available. Please sign in.');
            if (params.get('error') == 'expirationofpassword') msgelem.text('Sign in faild: The password has expired.');
            if (params.get('error') == 'appdeny') msgelem.text('OAuth2 succeeded but app not allowed.');
            if (params.get('error') == 'apikeyfail') msgelem.text('Authentication failed due to incorrect apikey.');
            if (params.get('error') == 'unauthorizedsite') msgelem.text('Access to an unauthorized site.');
            if (params.get('error') == 'lockout') msgelem.text('The account is locked.');
            if (params.get('error') == 'notfound') msgelem.text('The account is not found.');
            if (params.get('error') == 'invalid') msgelem.text('The account is invalid.');
            if (params.get('warn') == 'passchange') msgelem.text('Your password has not been changed or is about to expire. Please change your password.');
            if (params.get('error') == 'planoutofperiod') msgelem.text('Your plan is currently inactive.');
            if (params.get('error') == 'usersnotfound') msgelem.text('No users found. Please contact the administrator.');
            if (params.get('warn') == 'plannotice') msgelem.text('Your plan is about to expire.');
            $('<button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>').appendTo(elem);
            $('body').prepend(elem);
            if (params.get('warn') == 'totp_required') {
                elem.remove();
                $('.form-totp').show();
                $('.form-signin').hide();
                $('.form-signin-totp-code').focus();
            }
            if (params.get('warn') == 'totp_invalid') {
                msgelem.text('Two-Factor Authentication code is invalid.');
                $('.form-totp').show();
                $('.form-signin').hide();
                $('.form-signin-totp-code').focus();
            }
        }
    }
});
/**
 * バージョンモーダルを初期化
 */
cmdbox.init_version_modal = () => {
    $('#versions_modal').on('shown.bs.modal', async () => {
        // cmdboxのバージョン情報取得
        const versions_func = async (tabid, title, icon, url) => {
            const tab = $(`<li class="nav-item" role="presentation">`)
            const btn = $(`<button class="nav-link mt-2" id="${tabid}-tab" data-bs-toggle="tab" data-bs-target="#${tabid}" type="button" role="tab" aria-controls="${tabid}" aria-selected="true"/>`);
            const img = $(`<img class="me-2" src="${icon}" width="32" height="32"/>`);
            img.on('error', (e)=>img.remove());
            if (icon) {
                btn.append(img);
                btn.append(`<span>${title}</span>`);
            } else {
                btn.addClass('mt-2');
                btn.html(title);
            }
            tab.append(btn);
            $('.version-tabs').prepend(tab);
            if (!url) return;
            const tabcont = $(`<div class="tab-pane fade" id="${tabid}" role="tabpanel" aria-labelledby="${tabid}-tab"/>`);
            $('.version-content').prepend(tabcont);
            const res = await fetch(url, {method: 'GET'});
            if (res.status != 200) cmdbox.message({'error':`${res.status}: ${res.statusText}`}, true, true);
            const vi = await res.json();
            vi.forEach((v, i) => {
                v = v.replace(/<([^>]+)>/g, '<a href="$1" target="_blank">$1</a>');
                const div = $('<div></div>');
                tabcont.append(div);
                if(i==0) {
                    div.addClass('d-flex');
                    div.addClass('m-3');
                    $(`<h4><pre class="m-0">${v}</pre></h4>`).css('font-size', 'small').appendTo(div);
                } else if(i==1) {
                    div.addClass('m-3');
                    div.append(`<h4>${v}</h4>`);
                } else {
                    div.addClass('ms-5 me-5');
                    div.append(`<h6>${v}</h6>`);
                }
            });
            $('.version-tabs').find('.nav-link').removeClass('active');
            $('.version-content').children().removeClass('active').removeClass('show');
            $('.version-tabs').find('.nav-link').first().addClass('active');
            $('.version-content').children().first().addClass('active').addClass('show');
        }
        $('.version-tabs').html('');
        $('.version-content').html('<div class="tab-pane fade" id="versions_used" role="tabpanel" aria-labelledby="versions_used-tab">versions_used</div>');
        await versions_func('this_license', 'This License', null, 'this_license');
        await versions_func('versions_used', 'Used software', null, null);
        const res = await fetch('gui/version_info', {method: 'GET'});
        if (res.status != 200) cmdbox.message({'error':`${res.status}: ${res.statusText}`}, true, true);
        const verinfos = await res.json();
        for (const v of verinfos) {
            await versions_func(v['tabid'], v['title'], v['icon'], v['url']);
        }
        // usedのバージョン情報取得
        const versions_used_func = async () => {
            const res = await fetch('versions_used', {method: 'GET'});
            if (res.status != 200) cmdbox.message({'error':`${res.status}: ${res.statusText}`}, true, true);
            const vu =  await res.json();
            $('#versions_used').html('');
            const div = $('<div class="overflow-auto" style="height:calc(100vh - 260px);"></div>');
            const table = $('<table class="table table-bordered table-hover table-sm"></table>');
            const table_head = $('<thead class="table-dark bg-dark"></thead>');
            const table_body = $('<tbody></tbody>');
            table.append(table_head);
            table.append(table_body);
            div.append(table);
            $('#versions_used').append(div);
            vu.forEach((row, i) => {
                const tr = $('<tr></tr>');
                row.forEach((cel, j) => {
                    const td = $('<td></td>').addClass('i18n').text(cel);
                    tr.append(td);
                });
                if(i==0) table_head.append(tr);
                else table_body.append(tr);
            });
        };
        versions_used_func();
    });
};
/**
 * モーダルボタン初期化
 */
cmdbox.init_modal_button = () => {
    // modal setting
    $('.modal-dialog').draggable({cursor:'move',cancel:'.modal-body, .modal-footer, button'});
    $('#filer_modal .modal-dialog').draggable({cursor:'move',cancel:'.modal-body, .modal-footer, button, .filer_address'});
    $('.btn_window_stack').off('click').on('click', (ev) => {
        const modal_dialog = $(ev.currentTarget).parents('.modal-dialog');
        modal_dialog.find('.btn_window_stack').css('margin-left', '0px').hide();
        modal_dialog.find('.btn_window').css('margin-left', 'auto').show();
        modal_dialog.removeClass('modal-fullscreen');
    });
    $('.btn_window').off('click').on('click', (ev) => {
        const modal_dialog = $(ev.currentTarget).parents('.modal-dialog');
        modal_dialog.find('.btn_window_stack').css('margin-left', 'auto').show();
        modal_dialog.find('.btn_window').css('margin-left', '0px').hide();
        modal_dialog.css('top', '').css('left', '').addClass('modal-fullscreen');
    });
    $('.btn_window_stack').css('margin-left', '0px').hide();
    $('.btn_window').css('margin-left', 'auto').show();
    $('.bbforce').off('click').on('click', async () => {
        await cmdbox.bbforce_cmd();
        cmdbox.hide_loading();
    });
    /* F5 and Ctrl+R 無効化
    $(document).on('keydown', (e) => {
        if ((e.which || e.keyCode) == 116) {
            return false;
        } else if ((e.which || e.keyCode) == 82 && e.ctrlKey) {
            return false;
        }
    });*/
};
cmdbox.bbforce_cmd = async () => {
    try {
        const res = await fetch('bbforce_cmd', {method: 'GET'});
        return await res.json();
    } catch (e) {
        console.warn(e);
        return {'warn': e.toString()};
    }
};
/**
 * ファイルサイズ表記を取得する
 * @param {number} size - ファイルサイズ
 * @returns {string} - ファイルサイズ表記
 */
cmdbox.calc_size = (size) => {
    const kb = 1024
    const mb = Math.pow(kb, 2)
    const gb = Math.pow(kb, 3)
    const tb = Math.pow(kb, 4)
    let target = null
    let unit = 'B'
    if (size >= tb) {
        target = tb
        unit = 'TB'
    } else if (size >= gb) {
        target = gb
        unit = 'GB'
    } else if (size >= mb) {
        target = mb
        unit = 'MB'
    } else if (size >= kb) {
        target = kb
        unit = 'KB'
    }
    const res = target !== null ? Math.floor((size / target) * 100) / 100 : size
    return `${res} ${unit}`
};
/**
 * カラーコードを取得する
 * @param {bool} color - カラーを指定。省略するとランダムなカラーコードを生成
 * @returns {string, array} - カラーコード
 **/
cmdbox.random_color = (color=undefined) => {
    if (!color) {
        color = [(~~(256 * Math.random())), (~~(256 * Math.random())), (~~(256 * Math.random()))];
    } else if (typeof color === 'string') {
        color = color.split(',').map(e => parseInt(e, 16));
    }
    code = color.map(e => ("00"+e.toString(16)).slice(-2)).join('');
    return code;
};
/**
 * カラーコードを取得する
 * @param {number} id - ラベルID
 * @returns {string} - カラーコード
 **/
cmdbox.make_color4id = (id=0) => {
    color = [(~~(256*(id/(256**3)))), (~~(256*(id/(256**2)))), (~~(256*(id/(256**1))))];
    code = color.map(e => ("00"+e.toString(16)).slice(-2)).join('');
    return code;
};
/**
 * ランダムな文字列を生成する
 * @param {number} length - 文字列の長さ
 * @returns {string} - ランダムな文字列
 **/
cmdbox.random_string = (length) => {
    const chars = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';
    return Array.from({length: length}, () => chars[Math.floor(Math.random() * chars.length)]).join('');
};
/**
 * ファイル名から拡張子を取り除いた文字列を取得する
 * @param {string} filename - ファイル名
 * @returns {string} - 拡張子を取り除いた文字列
 **/
cmdbox.chopext = (filename) => {
    return filename.replace(/\.[^/.]+$/, "");
};
/**
 * Imageオブジェクトを使用して画像を読み込むPromiseを生成する
 * @param {string} url - 画像のURL
 * @returns {Promise} - 画像の読み込みPromise
 **/
cmdbox.load_img_sync = (url) => {
    return new Promise((resolve, reject) => {
        const img = new Image();
        img.onload = () => resolve(img);
        img.onerror = () => reject(new Error(`Failed to load image's URL: ${url}`));
        img.src = url;
    });
};
/**
 * サーバーAPI実行
 * @param {object} opt - オプション
 * @returns {Promise} - レスポンス
 */
cmdbox.sv_exec_cmd = async (opt) => {
    try {
        const language = await cmdbox.getUserLanguage();
        opt = {...opt, 'language': language};
    } catch (e) {
        console.warn(e);
    }
    try {
        return fetch('exec_cmd', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(opt)
        }).then(response => response.json()).catch((e) => {
            console.warn(e);
            return {'warn': e.toString()};
        });
    } catch (e) {
        console.warn(e);
        return {'warn': e.toString()};
    }
};
/**
 * 指定間隔でサーバーAPI実行
 * @param {object} opt - オプション
 * @param {number} interval - 実行間隔（秒）
 * @param {function} success_func - 実行するコールバック関数
 * @param {number} start - 開始までの時間（秒）
 * @param {number} end - 実行を続ける時間（秒）
 * @param {function} error_func - エラー時のコールバック関数
 * @param {boolean} loading - ローディング表示の有無
 * @returns {Promise} - 完了時のPromise
 */
cmdbox.interval_exec_cmd = async (opt, interval, success_func, start=0, end=-1, error_func=null, loading=true) => {
    if (loading) cmdbox.show_loading();
    try {
        // start秒待機
        if (start > 0) {
            await new Promise(resolve => setTimeout(resolve, start * 1000));
        }
        const endTime = end > 0 ? Date.now() + (end * 1000) : Infinity;
        return new Promise((resolve, reject) => {
            const timer = setInterval(async () => {
                try {
                    // end秒経過したら停止
                    if (Date.now() >= endTime) {
                        clearInterval(timer);
                        if (loading) cmdbox.hide_loading();
                        resolve({'success': true});
                        return;
                    }
                    // サーバーAPI実行
                    let res = await cmdbox.sv_exec_cmd(opt);
                    if(res && !Array.isArray(res)) res = [res];
                    if (!res[0] || !res[0]['success']) {
                        if (error_func) {
                            const result = error_func(res);
                            // 結果がfalseの場合は停止
                            if (result === false) {
                                clearInterval(timer);
                                if (loading) cmdbox.hide_loading();
                                reject({'warn': true});
                                return;
                            }
                        }
                        console.warn(res);
                        //cmdbox.message(res, true, true);
                        return;
                    }
                    const result = await success_func(opt, res);
                    // 結果がfalseの場合は停止
                    if (result === false) {
                        clearInterval(timer);
                        // コールバック関数を実行
                        if (loading) cmdbox.hide_loading();
                        resolve({'success': true});
                        return;
                    }
                    return;
                } catch (e) {
                    clearInterval(timer);
                    console.error(e);
                    if (loading) cmdbox.hide_loading();
                    if (error_func) {
                        error_func({'error': e.toString()});
                    }
                    reject(e);
                }
            }, interval*1000);
        });
    } catch (e) {
        console.error(e);
        if (loading) cmdbox.hide_loading();
        if (error_func) {
            error_func({'error': e.toString()});
        }
    }
};
/**
 * サーバーAPI実行（SSE対応）
 * @param {object} opt - オプション
 * @param {function} error_func - エラー時のコールバック関数
 * @param {boolean} loading - ローディング表示の有無
 * @param {function} sse_cb - SSEメッセージ受信時のコールバック関数
 * @returns {Promise} - レスポンス
 */
cmdbox.sse_exec_cmd = async (opt, error_func=null, loading=true, sse_cb=null) => {
    if (loading) cmdbox.show_loading();
    if (sse_cb) {
        const queryString = new URLSearchParams(opt).toString();
        const evtSource = new EventSource(`exec_sse_cmd?${queryString}`, {withCredentials: true,});
        evtSource.onmessage = function(event) {
            try {
                console.log('SSE message received:', event.data);
                const data = JSON.parse(event.data);
                sse_cb(data);
                if (data['success'] || data['error'] || data['warn']) {
                    evtSource.close();
                    if (loading) cmdbox.hide_loading();
                }
            } catch(e) {
                console.error('Error parsing SSE data:', e);
            }
        };
        evtSource.onerror = function(e) {
            evtSource.close();
            if (loading) cmdbox.hide_loading();
            if (error_func) error_func({'error': `An error occurred during command execution.(${e})`});
        };
        return;
    }
    return cmdbox.sv_exec_cmd(opt).then(res => {
        if(res && Array.isArray(res) && res.length <=0) {
            if (loading) cmdbox.hide_loading();
            return res;
        }
        if (loading) cmdbox.hide_loading();
        if (res['success']) return res;
        if (!res[0] || !res[0]['success']) {
            if (error_func) {
                error_func(res);
                return;
            }
            console.warn(res);
            //cmdbox.message(res, true, true);
            return res;
        }
        return res[0];
    });
};
/**
 * 接続情報取得
 * @param {bool} do_sv_exec_cmd - cmdbox.sv_exec_cmdを使用してserverモードのlistコマンドを実行する場合はtrue
 * @param {$} parent_elem - 接続先情報のhidden要素を含む祖先要素
 * @returns {object | Promise} - 接続情報又はPromise
 */
cmdbox.get_server_opt = (do_sv_exec_cmd, parent_elem) => {
    if (do_sv_exec_cmd) {
        const prom = fetch('get_server_opt', {method: 'GET'}).then(res => res.json()).then(opt => {
            cmdbox.initargs = opt;
            parent_elem.find('.filer_host').val(opt['host']);
            parent_elem.find('.filer_port').val(opt['port']);
            parent_elem.find('.filer_password').val(opt['password']);
            parent_elem.find('.filer_svname').val(opt['svname']);
            parent_elem.find('.filer_client_data').val("client");
            parent_elem.find('.filer_client_data').val(opt['data']);
        });
        return prom;
    }
    try {
        const filer_host = parent_elem.find('.filer_host').val();
        const filer_port = parent_elem.find('.filer_port').val();
        const filer_password = parent_elem.find('.filer_password').val();
        const filer_svname = parent_elem.find('.filer_svname').val();
        const filer_scope = parent_elem.find('.filer_scope').val();
        const filer_client_data = parent_elem.find('.filer_client_data').val();
        return {"host":filer_host, "port":filer_port, "password":filer_password, "svname":filer_svname, "scope": filer_scope, "client_data": filer_client_data};
    } catch (e) {
        console.log(e);
        return {};
    }
};
/**
 * サーバーリスト取得
 * @param {$} parent_elem - 接続先情報のhidden要素を含む祖先要素
 * @param {function} call_back_func - サーバーリストを選択した時のコールバック関数
 * @param {bool} server_only - サーバーのみ表示
 * @param {bool} current_only - カレントのみ表示
 */
cmdbox.load_server_list = (parent_elem, call_back_func, server_only, current_only) => {
    cmdbox.show_loading();
    parent_elem.find('.filer_svnames').remove();
    const mk_func = (elem) => {return ()=>{
        parent_elem.find('.filer_server_bot').text(elem.attr('data-svname'));
        parent_elem.find('.filer_host').val(elem.attr('data-host'));
        parent_elem.find('.filer_port').val(elem.attr('data-port'));
        parent_elem.find('.filer_password').val(elem.attr('data-password'));
        parent_elem.find('.filer_svname').val(elem.attr('data-svname'));
        parent_elem.find('.filer_scope').val(elem.attr('data-scope'));
        parent_elem.find('.filer_client_data').val(elem.attr('data-client_data'));
        if (call_back_func) call_back_func(cmdbox.get_server_opt(false, parent_elem));
        //fsapi.tree(fsapi.right, "/", fsapi.right.find('.tree-menu'), false);
    }};
    if (!cmdbox.initargs['client_only'] && !current_only) {
        const opt = cmdbox.get_server_opt(false, parent_elem);
        opt['mode'] = 'server';
        opt['cmd'] = 'list';
        delete opt['svname'];
        cmdbox.sv_exec_cmd(opt).then(res => {
            if(res && res['success']) res = [res];
            if(!res[0] || !res[0]['success']) {
                cmdbox.message(res, true, true);
                return;
            }
            if(res.length<=0 || !res[0]['success']) {
                cmdbox.hide_loading();
                return;
            }
            const svnames = {};
            res[0]['success']['data'].forEach(elem => {
                const svname = elem['svname'].split('-')[0];
                if (svnames[svname]) return;
                svnames[svname] = true;
                const a_elem = $(`<a class="dropdown-item" href="#" data-client_data="">server ( ${svname} )</a>`);
                a_elem.attr('data-host', opt['host']);
                a_elem.attr('data-port', opt['port']);
                a_elem.attr('data-password', opt['password']);
                a_elem.attr('data-svname', svname);
                a_elem.attr('data-scope', "server");
                a_elem.off("click").on("click", mk_func(a_elem));
                const li_elem = $('<li class="filer_svnames"></li>').append(a_elem);
                parent_elem.find('.filer_server').append(li_elem);
            });
            parent_elem.find('.filer_server').find('.dropdown-item:first').click();
        }).catch((e) => {
            console.log(e);
        }).finally(() => {
            cmdbox.hide_loading();
        });
    }
    const cl = (label, local_dir) => {
        const a_elem = $(`<a class="dropdown-item" href="#">${label}</a>`);
        a_elem.attr('data-host', cmdbox.initargs['host']);
        a_elem.attr('data-port', cmdbox.initargs['port']);
        a_elem.attr('data-password', cmdbox.initargs['password']);
        a_elem.attr('data-svname', label);
        a_elem.attr('data-scope', label);
        a_elem.attr('data-client_data', local_dir);
        a_elem.off("click").on("click", (event) => {
            parent_elem.find('.filer_address').val(current_only ? '.' : '/');
            mk_func($(event.target))();
        });
        const li_elem = $('<li class="filer_svnames"></li>').append(a_elem);
        parent_elem.find('.filer_server').append(li_elem);
    }
    if (current_only) cl('current', '.');
    else if (!server_only) {
        cl('client', cmdbox.initargs['data']);
        cl('current', '.');
    }
    parent_elem.find('.filer_server').find('.dropdown-item:first').click();
};
/**
 * deployリスト取得
 * @param {$} target - 接続先情報のhidden要素を含む祖先要素
 * @param {function} error_func - エラー時のコールバック関数
 * @returns {Promise} - レスポンス
 **/
cmdbox.deploy_list = (target, error_func=undefined) => {
    const opt = cmdbox.get_server_opt(false, target);
    opt['mode'] = 'client';
    opt['cmd'] = 'deploy_list';
    cmdbox.show_loading();
    return cmdbox.sv_exec_cmd(opt).then(res => {
        if(!res[0] || !res[0]['success']) {
            if (error_func) {
                error_func(res);
                return;
            }
            cmdbox.hide_loading();
            cmdbox.message(res, true, true);
            return;
        }
        if (!res[0]['success']['data']) {
            cmdbox.hide_loading();
            return
        }
        return res[0]['success'];
    });
};
/**
 * 現在時刻取得
 * @param {function} error_func - エラー時のコールバック関数
 * @returns {Promise} - レスポンス
 **/
cmdbox.current_time = (error_func=undefined) => {
    const opt = {};
    opt['mode'] = 'client';
    opt['cmd'] = 'time';
    cmdbox.show_loading();
    return cmdbox.sv_exec_cmd(opt).then(res => {
        const result = Array.isArray(res) ? res : [res];
        if(!result[0] || !result[0]['success']) {
            if (error_func) {
                error_func(result);
                return;
            }
            cmdbox.hide_loading();
            cmdbox.message(result, true, true);
            return;
        }
        if (!result[0]['success']['data']) {
            cmdbox.hide_loading();
            return
        }
        return result[0]['success'];
    });
};
/**
 * 指定したコマンドが実行可能かどうかを確認する
 * @param {string} mode - モード（client/server/web）
 * @param {string} cmd - コマンド
 * @param {function} error_func - エラー時のコールバック関数
 * @returns {Promise} - レスポンス
 **/
cmdbox.check_cmd = (mode, cmd, error_func=undefined) => {
    const opt = {};
    opt['mode'] = 'cmd';
    opt['cmd'] = 'check';
    opt['chk_mode'] = mode;
    opt['chk_cmd'] = cmd;
    cmdbox.show_loading();
    return cmdbox.sv_exec_cmd(opt).then(res => {
        const result = Array.isArray(res) ? res : [res];
        if(!result[0] || !result[0]['success']) {
            if (error_func) {
                error_func(result);
                return false;
            }
            cmdbox.hide_loading();
            cmdbox.message(result, true, true);
            return false;
        }
        if (!result[0]['success']['data']) {
            cmdbox.hide_loading();
            return false;
        }
        return result[0]['success']['data'];
    });
};
/**
 * 現在のユーザー情報取得
 * @returns {Promise} - レスポンス
 */
cmdbox.user_info = async () => {
    const res = await fetch('gui/user_info', {method: 'GET'});
    if (!res.ok) return null;
    try {
        const user = await res.json()
        return user;
    } catch (e) {
        return null;
    }
};
/**
 * 新しいパスワード取得
 * @param {number} pass_length - パスワードの長さ
 * @param {number} pass_count - パスワードの数
 * @param {string} use_alphabet - アルファベットを使用するかどうか
 * @param {string} use_number - 数字を使用するかどうか
 * @param {string} use_symbol - 記号を使用するかどうか
 * @param {string} similar - 似た文字を除外するかどうか
 * @param {function} error_func - エラー時のコールバック関数
 * @returns {Promise} - レスポンス
 **/
cmdbox.genpass = (pass_length=16, pass_count=1, use_alphabet="both", use_number="use", use_symbol="use", similar="exclude", error_func=undefined) => {
    const opt = {};
    opt['mode'] = 'web';
    opt['cmd'] = 'genpass';
    opt['pass_length'] = pass_length;
    opt['pass_count'] = pass_count;
    opt['use_alphabet'] = use_alphabet;
    opt['use_number'] = use_number;
    opt['use_symbol'] = use_symbol;
    opt['similar'] = similar;
    cmdbox.show_loading();
    return cmdbox.sv_exec_cmd(opt).then(res => {
        if(!res || !res['success']) {
            cmdbox.hide_loading();
            if (error_func) {
                error_func(res);
                return;
            }
            cmdbox.message(res, true, true);
            return res;
        }
        const ret = res['success'];
        cmdbox.hide_loading();
        return ret['passwords'];
    });
};
/**
 * ファイルリスト取得
 * @param {$} target - 接続先情報のhidden要素を含む祖先要素
 * @param {string} svpath - サーバーパス
 * @param {bool} recursive - 再帰的に取得するかどうか
 * @param {function} error_func - エラー時のコールバック関数
 * @param {function} exec_cmd - サーバーAPI実行関数
 * @returns {Promise} - レスポンス
 **/
cmdbox.file_list = (target, svpath, recursive=false, error_func=undefined, exec_cmd=undefined) => {
    const opt = cmdbox.get_server_opt(false, target);
    opt['mode'] = 'client';
    opt['cmd'] = 'file_list';
    opt['svpath'] = svpath;
    opt['recursive'] = recursive ? true : false;
    cmdbox.show_loading();
    const exec = exec_cmd ? exec_cmd : cmdbox.sv_exec_cmd;
    return exec(opt).then(res => {
        if (res && res['success']) res = [res];
        if (!res[0] || !res[0]['success']) {
            if (error_func) {
                error_func(res);
                return;
            }
            cmdbox.hide_loading();
            cmdbox.message(res, true, true);
            return;
        }
        return res[0]['success'];
    });
};
/**
 * ファイルダウンロード
 * @param {$} target - 接続先情報のhidden要素を含む祖先要素
 * @param {string} svpath - サーバーパス
 * @param {function} error_func - エラー時のコールバック関数
 * @param {function} exec_cmd - サーバーAPI実行関数
 * @returns {Promise} - レスポンス
 **/
cmdbox.file_download = (target, svpath, error_func=undefined, exec_cmd=undefined) => {
    const opt = cmdbox.get_server_opt(false, target);
    opt['mode'] = 'client';
    opt['cmd'] = 'file_download';
    opt['svpath'] = svpath;
    opt['capture_maxsize'] = 1024**3*10;
    cmdbox.show_loading();
    const exec = exec_cmd ? exec_cmd : cmdbox.sv_exec_cmd;
    return exec(opt).then(res => {
        if (res && res['success']) res = [res];
        if (!res[0] || !res[0]['success'] || !res[0]['success']['data']) {
            if (error_func) {
                error_func(res);
                return;
            }
            cmdbox.hide_loading();
            cmdbox.message(res, true, true);
            return;
        }
        return res[0]['success'];
    }).catch((e) => {
        console.log(e);
    });
};
/**
 * ファイルアップロード
 * @param {$} target - 接続先情報のhidden要素を含む祖先要素
 * @param {string} svpath - サーバーパス
 * @param {FormData} formData - ファイルデータ
 * @param {bool} overwrite - 上書きするかどうか
 * @param {function} progress_func - 進捗状況を表示する関数。呼出時の引数はe(イベントオブジェクト)のみ
 * @param {function} success_func - 成功時のコールバック関数。呼出時の引数はtarget, svpath, data
 * @param {function} error_func - エラー時のコールバック関数。呼出時の引数はtarget, svpath, data
 * @param {bool} async_fg - 非同期で実行するかどうか
 */
cmdbox.file_upload = (target, svpath, formData, overwrite=false, progress_func=undefined, success_func=undefined, error_func=undefined, async_fg=true) => {
    const param = {method: 'POST', body: formData};
    const opt = cmdbox.get_server_opt(false, target);
    let param_str = '';
    /*param_str += `host=${encodeURI(opt['host'])}`;
    param_str += `&port=${encodeURI(opt['port'])}`;
    param_str += `&password=${encodeURI(opt['password'])}`;
    param_str += `&svname=${encodeURI(opt['svname'])}`;*/
    param_str += `&overwrite=${!!overwrite}`;
    param_str += `&svpath=${encodeURI(svpath)}`;
    param_str += `&scope=${encodeURI(opt['scope'])}`;
    //param_str += `&client_data=${encodeURI(opt['client_data'])}`;
    $.ajax({ // fetchだとxhr.upload.onprogressが使えないため、$.ajaxを使用
        url: `filer/upload?${param_str}`,
        type: 'POST',
        processData: false,
        contentType: false,
        async: async_fg,
        data: formData,
        xhr: function() {
            const xhr = $.ajaxSettings.xhr();
            xhr.upload.onprogress = function(e) {
                if (e.lengthComputable && progress_func) {
                    progress_func(e);
                }
            };
            return xhr;
        },
        success: function(data) {
            if (success_func) {
                success_func(target, svpath, data);
            }
        },
        error: function(data) {
            console.log(data);
            cmdbox.message(data, true, true);
            if (error_func) {
                error_func(target, svpath, data);
            }
        }
    });
}
/**
 * ファイルコピ－
 * @param {$} target - 接続先情報のhidden要素を含む祖先要素
 * @param {string} from_path - コピー元パス
 * @param {string} to_path - コピー先パス
 * @param {bool} overwrite - 上書きするかどうか
 * @param {function} error_func - エラー時のコールバック関数
 * @param {function} exec_cmd - サーバーAPI実行関数
 * @returns {Promise} - レスポンス
 */
cmdbox.file_copy = (target, from_path, to_path, overwrite=false, error_func=undefined, exec_cmd=undefined) => {
    const opt = cmdbox.get_server_opt(false, target);
    opt['mode'] = 'client';
    opt['cmd'] = 'file_copy';
    opt['from_path'] = from_path;
    opt['to_path'] = to_path;
    opt['overwrite'] = overwrite;
    cmdbox.show_loading();
    const exec = exec_cmd ? exec_cmd : cmdbox.sv_exec_cmd;
    return exec(opt).then(res => {
        if (res && res['success']) res = [res];
        if (!res[0] || !res[0]['success']) {
            if (error_func) {
                error_func(res);
                return;
            }
            cmdbox.hide_loading();
            cmdbox.message(res, true, true);
            return;
        }
        return res[0]['success'];
    });
};
/**
 * ファイル移動
 * @param {$} target - 接続先情報のhidden要素を含む祖先要素
 * @param {string} from_path - 移動元パス
 * @param {string} to_path - 移動先パス
 * @param {function} error_func - エラー時のコールバック関数
 * @param {function} exec_cmd - サーバーAPI実行関数
 * @returns {Promise} - レスポンス
 */
cmdbox.file_move = (target, from_path, to_path, error_func=undefined, exec_cmd=undefined) => {
    const opt = cmdbox.get_server_opt(false, target);
    opt['mode'] = 'client';
    opt['cmd'] = 'file_move';
    opt['from_path'] = from_path;
    opt['to_path'] = to_path;
    cmdbox.show_loading();
    const exec = exec_cmd ? exec_cmd : cmdbox.sv_exec_cmd;
    return exec(opt).then(res => {
        if (res && res['success']) res = [res];
        if (!res[0] || !res[0]['success']) {
            if (error_func) {
                error_func(res);
                return;
            }
            cmdbox.hide_loading();
            cmdbox.message(res, true, true);
            return;
        }
        return res[0]['success'];
    });
};
/**
 * ファイル削除
 * @param {$} target - 接続先情報のhidden要素を含む祖先要素
 * @param {string} svpath - サーバーパス
 * @param {function} error_func - エラー時のコールバック関数
 * @param {function} exec_cmd - サーバーAPI実行関数
 * @returns {Promise} - レスポンス
 **/
cmdbox.file_remove = (target, svpath, error_func=undefined, exec_cmd=undefined) => {
    const opt = cmdbox.get_server_opt(false, target);
    opt['mode'] = 'client';
    opt['cmd'] = 'file_remove';
    opt['svpath'] = svpath;
    cmdbox.show_loading();
    const exec = exec_cmd ? exec_cmd : cmdbox.sv_exec_cmd;
    return exec(opt).then(res => {
        if (res && res['success']) res = [res];
        if (!res[0] || !res[0]['success']) {
            if (error_func) {
                error_func(res);
                return;
            }
            cmdbox.hide_loading();
            cmdbox.message(res, true, true);
            return;
        }
        return res[0]['success'];
    });
};
/**
 * ディレクトリ削除
 * @param {$} target - 接続先情報のhidden要素を含む祖先要素
 * @param {string} svpath - サーバーパス
 * @param {function} error_func - エラー時のコールバック関数
 * @param {function} exec_cmd - サーバーAPI実行関数
 * @returns {Promise} - レスポンス
 **/
cmdbox.file_rmdir = (target, svpath, error_func=undefined, exec_cmd=undefined) => {
    const opt = cmdbox.get_server_opt(false, target);
    opt['mode'] = 'client';
    opt['cmd'] = 'file_rmdir';
    opt['svpath'] = svpath;
    cmdbox.show_loading();
    const exec = exec_cmd ? exec_cmd : cmdbox.sv_exec_cmd;
    return exec(opt).then(res => {
        if (res && res['success']) res = [res];
        if (!res[0] || !res[0]['success']) {
            if (error_func) {
                error_func(res);
                return;
            }
            cmdbox.hide_loading();
            cmdbox.message(res, true, true);
            return;
        }
        return res[0]['success'];
    });
};
/**
 * ディレクトリ作成
 * @param {$} target - 接続先情報のhidden要素を含む祖先要素
 * @param {string} svpath - サーバーパス
 * @param {function} error_func - エラー時のコールバック関数
 * @param {function} exec_cmd - サーバーAPI実行関数
 * @returns {Promise} - レスポンス
 **/
cmdbox.file_mkdir = (target, svpath, error_func=undefined, exec_cmd=undefined) => {
    const opt = cmdbox.get_server_opt(false, target);
    opt['mode'] = 'client';
    opt['cmd'] = 'file_mkdir';
    opt['svpath'] = svpath;
    cmdbox.show_loading();
    const exec = exec_cmd ? exec_cmd : cmdbox.sv_exec_cmd;
    return exec(opt).then(res => {
        if (res && res['success']) res = [res];
        if (!res[0] || !res[0]['success']) {
            if (error_func) {
                error_func(res);
                return;
            }
            cmdbox.hide_loading();
            cmdbox.message(res, true, true);
            return;
        }
        return res[0]['success'];
    });
};
/**
 * ファイル操作判定
 * @param {$} target - 接続先情報のhidden要素を含む祖先要素
 * @param {string} svpath - サーバーパス
 * @param {function} file_func - ファイル操作の種類。"copy", "download", "list", "mkdir", "move", "remove", "rmdir", "upload"
 * @param {function} error_func - エラー時のコールバック関数
 * @param {function} exec_cmd - サーバーAPI実行関数
 * @returns {Promise} - レスポンス
 */
cmdbox.file_is = (target, svpath, file_func, error_func=undefined, exec_cmd=undefined) => {
    const opt = cmdbox.get_server_opt(false, target);
    opt['mode'] = 'client';
    opt['cmd'] = 'file_is';
    opt['svpath'] = svpath;
    opt['file_func'] = file_func;
    cmdbox.show_loading();
    const exec = exec_cmd ? exec_cmd : cmdbox.sv_exec_cmd;
    return exec(opt).then(res => {
        if (res && res['success']) res = [res];
        if (!res[0] || !res[0]['success']) {
            if (error_func) {
                error_func(res);
                return;
            }
            cmdbox.hide_loading();
            cmdbox.message(res, true, true);
            return;
        }
        return res[0]['success'];
    });
};
/**
 * プログレスバー表示
 * @param {number} _min - 最小値
 * @param {number} _max - 最大値
 * @param {number} _now - 現在値
 * @param {string} _text - テキスト
 * @param {bool} _show - 表示するかどうか
 * @param {bool} _cycle - サイクル表示するかどうか
 */
cmdbox.progress = (_min, _max, _now, _text, _show, _cycle) => {
    const prog_elem = $('.progress');
    const bar_elem = prog_elem.find('.progress-bar');
    const bar_text = bar_elem.find('.progress-bar-text');
    if(_show) prog_elem.removeClass('d-none');
    else prog_elem.addClass('d-none');
    prog_elem.attr('aria-valuemin', _min);
    prog_elem.attr('aria-valuemax', _max);
    prog_elem.attr('aria-valuenow', _now);
    if (!_cycle) {
        const par = Math.floor((_now / (_max-_min)) * 10000) / 100
        bar_elem.css('left', 'auto').css('width', `${par}%`);
        bar_text.text(`${par.toFixed(2)}% ( ${_now} / ${_max} ) ${_text}`);
        if (cmdbox.progress_handle) clearTimeout(cmdbox.progress_handle);
    } else {
        let maxwidth = prog_elem.css('width');
        maxwidth = parseInt(maxwidth.replace('px', ''));
        let left = bar_elem.css('left');
        if (!left || left=='auto') left = 0;
        else left = parseInt(left.replace('px', ''));
        if (left > maxwidth) left = -200;
        left += 2;
        bar_elem.css('width', '200px').css('position', 'relative').css('left', `${left}px`);
        bar_text.text(_text?_text:'Server processing...');
        cmdbox.progress_handle = setTimeout(() => {
            if (!$('#loading').is('.d-none')) cmdbox.progress(_min, _max, _now, _text, _show, _cycle);
        }, 20);
    }
};
/**
 * ユーザーアイコンを取得
 * @returns {Promise<string>} - ユーザーアイコンのURL
 */
cmdbox.load_user_icon = async () => {
    const res = await fetch('gui/user_data/icon', {method:'GET'});
    if (!res.ok) return '';
    const b = await res.bytes();
    const blob = new Blob([b], {type: res.headers.get('Content-Type') || 'image/png'});
    return URL.createObjectURL(blob);
};
/**
 * ユーザーデータを保存
 * @param {string} cat - カテゴリ
 * @param {string} key - キー
 * @param {string} val - 値
 * @returns {Promise}
 */
cmdbox.save_user_data = async (cat, key, val) => {
    const formData = new FormData();
    formData.append('categoly', cat);
    formData.append('key', key);
    formData.append('val', val);
    const res = await fetch('gui/user_data/save', {method:'POST', body:formData});
    if (!res.ok) cmdbox.message({'error':`${res.status}: ${res.statusText}`}, true, true);
    const msg = await res.json()
    return msg;
};
/**
 * ユーザーデータを取得
 * @param {string} cat - カテゴリ
 * @param {string} key - キー
 * @returns {Promise}
 */
cmdbox.load_user_data = async (cat, key) => {
    const formData = new FormData();
    formData.append('categoly', cat);
    if (key) formData.append('key', key);
    const res = await fetch('gui/user_data/load', {method:'POST', body:formData});
    if (!res.ok) cmdbox.message({'error':`${res.status}: ${res.statusText}`}, false);
    try {
        const data = await res.json();
        return data;
    } catch (e) {
        return null;
    }
};
/**
 * ユーザーデータを削除
 * @param {string} cat - カテゴリ
 * @param {string} key - キー
 * @returns {Promise}
 */
cmdbox.delete_user_data = async (cat, key) => {
    const formData = new FormData();
    formData.append('categoly', cat);
    formData.append('key', key);
    const res = await fetch('gui/user_data/delete', {method:'POST', body:formData});
    if (!res.ok) cmdbox.message({'error':`${res.status}: ${res.statusText}`}, true, true);
    const data = await res.json();
    return data;
};
/**
 * コマンドピンを保存
 * @param {string} title - タイトル
 * @param {bool} pin - ピン
 */
cmdbox.save_cmd_pin = async (title, pin) => {
    return await cmdbox.save_user_data('cmdpins', title, pin?'on':'off');
};
/**
 * コマンドピンをロード
 * @param {string} title - タイトル
 * @returns {Promise}
 */
cmdbox.load_cmd_pin = async (title) => {
    return await cmdbox.load_user_data('cmdpins', title);
};
/**
 * パイプピンを保存
 * @param {string} title - タイトル
 * @param {bool} pin - ピン
 */
cmdbox.save_pipe_pin = async (title, pin) => {
    return await cmdbox.save_user_data('pipepins', title, pin?'on':'off');
};
/**
 * パイプピンをロード
 * @param {string} title - タイトル
 * @returns {Promise}
 */
cmdbox.load_pipe_pin = async (title) => {
    return await cmdbox.load_user_data('pipepins', title);
}
/**
 * コマンドモーダルのフォームを追加
 * @param {number} i - インデックス
 * @param {$} cmd_modal - コマンドモーダル
 * @param {$} row_content - 行コンテンツ
 * @param {object} row - 行データ(コマンドオプション)
 * @param {$} next_elem - 次の要素
 * @param {number} lcolsize - 横長のカラムサイズ
 * @param {number} scolsize - 通常のカラムサイズ
 * @returns {void}
 */
cmdbox.add_form_func = (i, cmd_modal, row_content, row, next_elem, lcolsize=12, scolsize=6) => {
    const target_name = row.opt;
    // clmsg_idのオプションは隠しオプション扱い。restapiで指定はできる。
    if (target_name=='clmsg_id') return;
    let input_elem, elem;
    if(!row.choice) {
        // 選択肢がない場合
        if(row.type=='text') {
            elem = $(`<div class="col-${lcolsize} mb-3">` // row_content_template_text
                    +'<div class="input-group">'
                    +'<label class="input-group-text row_content_template_title">title</label>'
                    +'<textarea class="form-control row_content_template_input" rows="1" style="field-sizing:content;max-height:300px;"></textarea>'
                    +'</div></div>');
        } else if(row.type=='rtext') {
            elem = $(`<div class="col-${lcolsize} mb-3">` // row_content_template_text
                    +'<div class="input-group">'
                    +'<label class="input-group-text row_content_template_title">title</label>'
                    +'<textarea class="form-control row_content_template_input" rows="1" style="field-sizing:content;max-height:300px;"></textarea>'
                    +'</div></div>');
            const textarea = elem.find('.row_content_template_input');
            const easyMDE = new EasyMDE({
                element: textarea[0],
                previewImagesInEditor: true, // 画像のプレビュー
                lineNumbers: true, // 行番号を表示
                lineWrapping: true, // 行の折り返し
                minHeight: "100px", // 最小高さ
                status: false, // ステータスバーを非表示
                toolbar: [ // ツールバー
                    'undo', 'redo', '|',
                    'heading-1', 'heading-2', 'heading-3', 'horizontal-rule', '|',
                    'bold', 'italic', 'strikethrough', '|',
                    'unordered-list', 'ordered-list', 'check-list', '|',
                    'link', 'image', 'table', '|',
                    //'code', 'quote', '|',
                    'preview'
                ],
                toolbarButtonClassPrefix: "mde"
            });
            const proto = Object.getPrototypeOf(textarea[0]);
            const descriptor = Object.getOwnPropertyDescriptor(proto, 'value');
            Object.defineProperty(textarea[0], 'value', {
                configurable: true,
                get() {
                    return descriptor.get.call(this);
                },
                set(newValue) {
                    descriptor.set.call(this, newValue);
                    easyMDE.value(newValue);
                    cmd_modal?.off('shown.bs.modal').on('shown.bs.modal', () => {
                        easyMDE.codemirror.refresh();
                    });
                }
            });
            elem.find('.EasyMDEContainer').addClass('form-control p-0');
            easyMDE.codemirror.on('change', () => {
                descriptor.set.call(textarea[0], easyMDE.value());
            });
        } else if(row.type=='dict') {
            elem = $(`<div class="col-${lcolsize} mb-3">` // row_content_template_dict
                    +'<div class="input-group">'
                    +'<label class="input-group-text row_content_template_title">title</label>'
                    +'<input type="text" class="form-control row_content_key row_content_template_input">'
                    +'<label class="input-group-text">=</label>'
                    +'<input type="text" class="form-control row_content_val row_content_template_input">'
                    +'</div></div>');
        } else if (row.type=='passwd') {
            elem = $(`<div class="col-${scolsize} mb-3">` // row_content_template_str
                    +'<div class="input-group">'
                    +'<label class="input-group-text row_content_template_title">title</label>'
                    +'<input type="password" class="form-control row_content_template_input">'
                    +'<button class="btn btn-secondary gen_buton" type="button">'
                    +'<svg class="bi bi-magic" width="16" height="16" fill="currentColor"><use href="#svg_magic_btn"></use></svg>'
                    +'</button>'
                    +'<button class="btn btn-secondary eye_buton" type="button">'
                    +'<svg class="bi bi-eyeslash" width="16" height="16" fill="currentColor"><use href="#svg_eyeslash_btn"></use></svg>'
                    +'<svg class="bi bi-eye d-none" width="16" height="16" fill="currentColor"><use href="#svg_eye_btn"></use></svg>'
                    +'</button>'
                    +'</div></div>');
            elem.find('.gen_buton').on('click', function() {
                const elem = $(this);
                cmdbox.genpass().then((pass) => {
                if (!pass || pass.length == 0) return;
                    elem.parent().find('input').val(pass[0]['password']);
                });
            });
            elem.find('.eye_buton').on('click', function() {
                const elem = $(this);
                elem.find('svg').toggleClass('d-none');
                const i = elem.parent().find('input');
                i.attr('type', i.attr('type')==='password'?'text':'password');
            });
        } else {
            elem = $(`<div class="col-${scolsize} mb-3">` // row_content_template_str
                    +'<div class="input-group">'
                    +'<label class="input-group-text row_content_template_title">title</label>'
                    +'<input type="text" class="form-control row_content_template_input">'
                    +'</div></div>');
        }
        if (next_elem) next_elem.after(elem);
        else row_content.append(elem);
        input_elem = elem.find('.row_content_template_input');
        if(row.type=='date') input_elem.attr('type', 'date');
        else if(row.type=='datetime') input_elem.attr('type', 'datetime-local');
        else if(row.type=='int') input_elem.attr('type', 'number');
        else if(row.type=='float') input_elem.attr('type', 'number');
        input_elem.removeClass('row_content_template_input');
        input_elem.val(row.default);
    }
    else {
        // 選択肢がある場合
        let select_html = `<select class="form-select row_content_template_select"${row.type=='mlist'?' multiple':''}></select>`;
        if (row.choice_edit){
            select_html = `<input type="text" class="form-control row_content_key row_content_template_input"/>`;
            select_html+= `<datalist class="row_content_template_select"></datalist>`;
        }
        if(row.type=='dict') {
            if (Array.isArray(row.choice)) {
                elem = $(`<div class="col-${lcolsize} mb-3">` // row_content_template_dict_choice
                        +'<div class="input-group">'
                        +'<label class="input-group-text row_content_template_title">title</label>'
                        +'<input type="text" class="form-control row_content_key row_content_template_input"/>'
                        +'<label class="input-group-text">=</label>'
                        + select_html
                        +'</div></div>');
            }
            else {
                elem = $(`<div class="col-${lcolsize} mb-3">` // row_content_template_dict_choice
                        +'<div class="input-group">'
                        +'<label class="input-group-text row_content_template_title">title</label>'
                        +'<select class="form-select row_content_key row_content_template_select"></select>'
                        +'<label class="input-group-text">=</label>'
                        + select_html
                        +'</div></div>');
            }
        } else {
            elem = $(`<div class="col-${scolsize} mb-3">` // row_content_template_choice
                    +'<div class="input-group">'
                    +'<label class="input-group-text row_content_template_title">title</label>'
                    + select_html
                    +'</div></div>');
        }
        if (next_elem) next_elem.after(elem);
        else row_content.append(elem);
        input_elem = elem.find('.row_content_template_select,.row_content_template_input');
        input_elem.removeClass('row_content_template_select').removeClass('row_content_template_input');
        if (row.choice_show) {
            input_elem.addClass('choice_show');
            input_elem.change(() => {
                let names = []
                for (const ns of Object.values(row.choice_show)) {
                    if (Array.isArray(ns)) {
                        ns.forEach(n => names.push(n));
                    } else {
                        names.push(ns);
                    }
                }
                names = [...new Set(names)];
                names.forEach(name => row_content.find(`:input[name="${name}"]`).parent().parent().hide());
                const v = input_elem.val();
                if (!row.choice_show[v]) return;
                row.choice_show[v].forEach(n => row_content.find(`:input[name="${n}"]`).parent().parent().show());
            });
        }
        // 配列をoptionタグに変換
        const mkopt = (arr) => {
            if (!arr) return '';
            const opt = arr.map(row => {
                if (row && typeof row === 'object') {
                    key = Object.keys(row)[0];
                    d = window.navigator.language=='ja'?row[key].description_ja:row[key].description_en;
                    return `<option value="${key}" description="${d}">${key}</option>`;
                }
                return `<option value="${row}" description="">${row}</option>`;
            }).join('');
            return opt;
        }
        if (Array.isArray(row.choice)) {
            // 配列の場合
            input_elem.html(mkopt(row.choice));
            input_elem.val(`${row.default!=null?row.default:''}`);
        } else {
            // 辞書の場合
            const cho = [row.choice['key'], row.choice['val']];
            let def = row.default!=null?[row.default, row.default]:null;
            if (row.default && typeof row.default === 'object') {
                def[0] = Object.keys(row.default)[0];
                def[1] = row.default[def[0]];
            }
            input_elem.each((i, e) => {
                $(e).html(mkopt(cho[i]));
                $(e).val(`${def!=null?def[i]:''}`);
            });
        }
    }
    let index = 0;
    if (cmd_modal.find(`:input[name="${target_name}"]`).length > 0) {
        index = 0;
        cmd_modal.find(`:input[name="${target_name}"][param_data_index]`).each((i, val) => {
            v = Number($(val).attr('param_data_index'));
            if (index <= v) index = v + 1;
        });
    }
    input_elem.attr('name', target_name);
    if(row.type=='dict') {
        input_elem.each((i, e) => {
            $(e).attr('id', target_name + (index + i));
            $(e).attr('param_data_index', (index + i));
        });
    } else {
        input_elem.attr('id', target_name + index);
        input_elem.attr('param_data_index', index);
    }
    input_elem.attr('required', row.required);
    input_elem.attr('param_data_type', row.type);
    input_elem.attr('param_data_multi', row.multi);
    input_elem.attr('param_data_web', row.web);
    if (row.web=='mask' || row.web=='readonly') {
        input_elem.attr('disabled', 'disabled');
    }
    // 選択肢編集可能な場合はinputのIDを参考にdatalistのIDを設定
    if (row.choice_edit) {
        input_elem.each((i, e) => {
            const elem = $(e), elem_id = elem.attr('id');
            elem.next().attr('id', elem_id + '_options');
            elem.attr('list', elem_id + '_options');
        });
    }
    // ファイルタイプの場合はファイラーモーダルを開くボタンを追加
    if(row.type=='file'){
        const btn = $('<button class="btn btn-secondary" type="button">file</button>');
        input_elem.parent().append(btn);
        const mk_func = (tid, tn, fileio) => {
            // tid, tnの値を残すためにクロージャーにする
            return () => {
                const current_path = $(`[id="${tid}"]`).val();
                const scope = cmd_modal.find(`[name*="scope"]`);
                if (fileio=="in" && scope.length<=0) {
                    cmdbox.choice_local_file(tid);
                    return;
                }
                const is_current = scope.val()=='current';
                fmodal.filer_modal_func(tid, tn, current_path, false, is_current);
            }
        }
        btn.click(mk_func(input_elem.attr('id'), input_elem.attr('name'), row.fileio));
    }
    // ディレクトリタイプの場合はファイラーモーダルを開くボタンを追加
    if(row.type=='dir'){
        const btn = $('<button class="btn btn-secondary" type="button">dir</button>');
        input_elem.parent().append(btn);
        const mk_func = (tid, tn) => {
            // tid, tnの値を残すためにクロージャーにする
            return () => {
                const current_path = $(`[id="${tid}"]`).val();
                const scope = cmd_modal.find(`[name*="scope"]`);
                const is_current = scope.length<=0 || scope.val()=='current';
                fmodal.filer_modal_func(tid, tn, current_path, true, is_current);
            }
        }
        btn.click(mk_func(input_elem.attr('id'), input_elem.attr('name')));
    }
    // コマンド実行ボタンを追加
    if(row.callcmd){
        const btn_a = $('<button class="btn btn-secondary callcmd_buton" type="button"></button>');
        btn_a.append('<svg class="bi bi-command" width="16" height="16" fill="currentColor"><use href="#btn_command"></use></svg>');
        input_elem.parent().append(btn_a);
        btn_a.click(eval(row.callcmd));
    }
    // マルチの場合は追加ボタンを追加
    if(row.multi){
        const btn_a = $('<button class="btn btn-secondary add_buton" type="button"></button>');
        btn_a.append('<svg class="bi bi-plus" width="16" height="16" fill="currentColor"><use href="#btn_plus"></use></svg>');
        input_elem.parent().append(btn_a);
        let mk_func = (row, next_elem) => {
            // row, next_elemの値を残すためにクロージャーにする
            return () => {
                const r = {...row};
                //r.hide = next_elem.is(':hidden');
                cmdbox.add_form_func(0, cmd_modal, row_content, r, next_elem, lcolsize, scolsize);
            }
        }
        btn_a.click(mk_func(row, input_elem.parent().parent()));
        // 2個目以降は削除ボタンを追加
        const len = cmd_modal.find(`:input[name="${target_name}"]`).length;
        if (row.type!='dict' && len > 1 || row.type=='dict' && len > 2) {
            mk_func = (del_elem, row) => {
                // del_elemの値を残すためにクロージャーにする
                return () => del_elem.remove();
            }
            const btn_t = $('<button class="btn btn-secondary" type="button"></button>');
            btn_t.append('<svg class="bi bi-trash" width="16" height="16" fill="currentColor"><use href="#btn_trash"></use></svg>');
            input_elem.parent().append(btn_t);
            btn_t.click(mk_func(input_elem.parent().parent(), row));
        }
    }
    if(row.type=='mlist') {
        const label = elem.find('label.input-group-text').addClass('justify-content-center px-1').css('flex-direction', 'column');
        const select = elem.find('select[multiple]').hide();
        select.after(`<ul class="list-group selected_options overflow-auto border" style="max-height:110px;width:calc(100% - 160px);"></ul>`);
        const selected_options = select.next('.selected_options');
        const observer = new MutationObserver((mutations) => {
            if (mutations && mutations.length <= 0) return;
            const hasAddedNodes = mutations.some(mutation => mutation.addedNodes.length > 0);
            if (!hasAddedNodes) return;
            const pid = select.attr('id');
            selected_options.empty();
            // 全選択・全解除ボタンを追加
            label.removeClass('text-decoration-underline').find('span');
            label.find('.mlist_bots').remove();
            const bots = $(`<div class="mlist_bots d-flex mt-2"></div>`).appendTo(label);
            const all_btn = $(`<button class="btn btn-sm btn-outline-secondary me-1" type="button">All</button>`).appendTo(bots);
            all_btn.click(() => {
                selected_options.find('input[type="checkbox"]').prop('checked', true).trigger('change');
            });
            const clear_btn = $(`<button class="btn btn-sm btn-outline-secondary" type="button">Clear</button>`).appendTo(bots);
            clear_btn.click(() => {
                selected_options.find('input[type="checkbox"]').prop('checked', false).trigger('change');
            });
            // 追加されたノードごとにチェックボックスを作成
            mutations.forEach((mutation, mutationIdx) => {
                mutation.addedNodes.forEach((n, nodeIdx) => {
                    const node = $(n);
                    if(!node.val()) return;
                    const uniqueId = `${pid}_${mutationIdx}_${nodeIdx}`;
                    const item = $(`<li class="list-group-item px-1 pb-0 border-0 text-nowrap"></li>`).appendTo(selected_options);
                    const check = $(`<input class="form-check-input me-2" type="checkbox" value="${node.val()}" id="${uniqueId}">`).appendTo(item);
                    check.prop('checked', node.prop('selected'));
                    $(`<label class="form-check-label" for="${uniqueId}">${node.val()}</label>`).appendTo(item);
                    check.change(() => {
                        const val = check.val();
                        const options = select.find('option');
                        options.each((i, o) => {
                            if ($(o).val()==val) {
                                if (check.prop('checked')) {
                                    $(o).prop('selected', true);
                                } else {
                                    $(o).prop('selected', false);
                                }
                            }
                        });
                    });
                });
            });
            // チェックボックスの幅を考慮して、selectの幅から他の要素の幅を引いた値をulの幅に設定
            window.setTimeout(() => {
                let width = '100%';
                select.parent().children().each((i, e) => {
                    if ($(e).is('ul') || $(e).is('select')) return;
                    width += ` - ${e.offsetWidth}px`;
                });
                selected_options.css('width', `calc(${width})`)
            },200);
        });
        // select要素の子ノードの変化を監視
        observer.observe(select[0], {childList: true, subtree: true});
    }
    const title = elem.find('.row_content_template_title');
    title.html('');
    title.attr('title', window.navigator.language=='ja'?row.description_ja:row.description_en)
    if (row.required) {
        title.append('<span class="text-danger i18n_attr" title="required" aria-label="required">*</span>');
    }
    if (row.choice_show) {
        title.append('<span class="text-primary i18n_attr" title="another option" aria-label="another option">*</span>');
    }
    title.append(`<span>${row.opt}</span>`);
    if (row.hide) {
        if (row_content.find('.row_content_hide').is(':hidden')) elem.hide();
        elem.addClass('row_content_hide');
    }
    if (row.opt=='help') {
        elem.find(':input').prop('disabled', true);
        elem.find('.row_content_template_title').remove();
    }
    cmdbox.process_attr_i18n(['title', 'aria-label'], elem);
}
/**
 * 指定したIDのinput要素にローカルファイルを選択するダイアログを表示し、選択されたファイルをサーバーにアップロードして、input要素の値にアップロード先のパスを設定します。
 * @param {string} unique_id - ユニークID
 * @returns {void}
 */
cmdbox.choice_local_file = (unique_id) => {
    const picker = $(`#picker_${unique_id}`).length>0?$(`#picker_${unique_id}`):$(`<input id="picker_${unique_id}" type="file" style="display:none;">`);
    $('body').append(picker);
    picker.off('change').on('change', async function() {
        let upload_target = null;
        try {
            const files = this.files;
            if (!files || files.length <= 0) return;
            cmdbox.show_loading();
            const user = await cmdbox.user_info();
            const user_name = user && user['name'] ? user['name'] : 'USER';
            const svpath = `/.users/${user_name}/.temp/`;
            const formData = new FormData();
            const file = files[0];
            formData.append('files', file);
            upload_target = $('<form class="d-none"><input class="filer_scope" type="hidden" value="client"></form>');
            $('body').append(upload_target);
            cmdbox.file_upload(upload_target, svpath, formData, false,
                undefined,
                (target, upath, data) => {
                    if (data != 'upload success') {
                        cmdbox.message(data, true, true);
                        cmdbox.hide_loading();
                        return;
                    }
                    $(`[id="${unique_id}"]`).val(`${svpath}${file.name}`);
                    cmdbox.hide_loading();
                },
                (target, upath, data) => {
                    cmdbox.message(data, true, true);
                    cmdbox.hide_loading();
                }
            );
        } catch (e) {
            cmdbox.hide_loading();
            cmdbox.message({'error': `${e}`}, true, true);
        } finally {
            picker.remove();
            if (upload_target) upload_target.remove();
        }
    });
    picker.click();
    return;
};

/**
 * コマンドボタンを実行します
 * @param {object} mode - モード
 * @param {string} cmd - コマンド
 * @param {object} params - パラメータ
 * @param {function} callback - コールバック関数
 * @param {string} title - コマンドタイトル
 * @param {string} opt_name - オプション名
 * @param {boolean} err_i18n - エラー発生時のメッセージを国際化するかどうか
 * @param {boolean} no_error - エラー発生時にメッセージを表示しないようにするかどうか
 * @param {boolean} cache_clear - キャッシュをクリアするかどうか
 * @returns {Promise} - レスポンス
 */
cmdbox.callcmd = async (mode, cmd, params, callback, title, opt_name, err_i18n=true, no_error=false, cache_clear=true) => {
    const opt = {
        mode: mode,
        cmd: cmd,
        ...params,
        cache_clear: !!cache_clear
    };
    let res = await fetch('exec_cmd', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify(opt)
    });
    if (res.status != 200) {
        if (!no_error) cmdbox.message({'error':`${res.status}: ${res.statusText}`}, err_i18n, true);
        console.log({'error':`${res.status}: ${res.statusText}`});
        return res;
    }
    try {
        res = await res.json();
    } catch (e) {
        if (!no_error) cmdbox.message({'error':`JSON parse error: ${e}`}, err_i18n, true);
        console.log({'error':`JSON parse error: ${e}`});
        return res;
    }
    if (res && res['success']) res = [res];
    if (!res[0] || !res[0]['success']) {
        if (!no_error) cmdbox.message(res, err_i18n, true);
        console.log({'error':res});
        return res;
    }
    if (!title || !opt_name) {
        if (callback) callback(res[0]['success']);
        return res;
    }
    return cmdbox.load_cmd(title).then(cmd_opt => {
        if (!cmd_opt || cmd_opt['error']) {
            if (!no_error) cmdbox.message(cmd_opt, err_i18n, true);
            console.log({'error':cmd_opt});
            return res;
        }
        if (callback) callback(res[0]['success']);
        else if (!cmd_opt[opt_name]) return res;
        $(`:input[name="${opt_name}"]`).val(cmd_opt[opt_name]);
    });
};
cmdbox.isAsync = (func) => {
    return func.constructor.name === "AsyncFunction";
};
cmdbox.load_cmd = async (title) => {
    const formData = new FormData();
    formData.append('title', title);
    const res = await fetch('gui/load_cmd', {method: 'POST', body: formData});
    if (res.status != 200) cmdbox.message({'error':`${res.status}: ${res.statusText}`}, true, true);
    return await res.json();
}
/**
 * コマンド選択肢取得
 * @param {string} mode - モード
 * @param {string} cmd - コマンド
 * @param {object} opt - オプション
 * @returns {Promise} - コマンドオプション
 */
cmdbox.get_cmd_choices = async (mode, cmd, opt={}) => {
    const formData = new FormData();
    formData.append('mode', mode);
    formData.append('cmd', cmd);
    formData.append('language', await cmdbox.getUserLanguage());
    const _opt = {mode:mode, cmd:cmd, language: await cmdbox.getUserLanguage(), ...opt?opt:{}};
    const res = await fetch('gui/get_cmd_choices', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(_opt)
    });
    if (res.status != 200) cmdbox.message({'error':`${res.status}: ${res.statusText}`}, true, true);
    return await res.json();
}
/**
 * コマンドフォームからパラメータを取得
 * @param {$} modal_elem 
 * @returns {object} - パラメータオブジェクト
 */
cmdbox.get_param = (modal_elem) => {
    modal_elem.find('.is-invalid, .is-valid').removeClass('is-invalid').removeClass('is-valid');
    const opt = {};
    const title = modal_elem.find('[name="title"]').val();
    opt["modal_mode"] = modal_elem.find('[name="modal_mode"]').val();
    opt["mode"] = modal_elem.find('[name="mode"]').val();
    opt["cmd"] = modal_elem.find('[name="cmd"]').val();
    if(!opt["mode"]) delete opt["mode"];
    if(!opt["cmd"]) delete opt["cmd"];
    opt["title"] = title;
    const isFloat = (i) => {
        try {
            n = Number(i);
            return n % 1 !== 0;
        } catch(e) {
            return false;
        }
    }
    const isInt = (i) => {
        try {
            n = Number(i);
            return n % 1 === 0;
        } catch(e) {
            return false;
        }
    }
    // フォームの入力値をチェック（不正な値があればフォームに'is-invalid'クラスを付加する）
    const dict_buf = {};
    modal_elem.find('.row_content, .row_content_common').find('input, select, textarea').each((i, elem) => {
        const data_name = $(elem).attr('name');
        let data_val = $(elem).val();
        const data_type = $(elem).attr('param_data_type');
        const data_web = $(elem).attr('param_data_web');
        const data_index = parseInt($(elem).attr('param_data_index'));
        const data_multi = $(elem).attr('param_data_multi');
        if ($(elem).attr('required') && (!data_val || data_val=='')) {
            $(elem).addClass('is-invalid');
        } else if (data_type=='int' && !data_web) {
            if(data_val && data_val!='') {
                if(!isInt(data_val)) $(elem).addClass('is-invalid');
                else {
                    $(elem).removeClass('is-invalid');
                    $(elem).addClass('is-valid');
                    data_val = parseInt(data_val);
                }
            } else {
                $(elem).removeClass('is-invalid');
                $(elem).addClass('is-valid');
            }
        } else if (data_type=='float') {
            if(data_val && data_val!='') {
                if(!isFloat(data_val) && !isInt(data_val)) $(elem).addClass('is-invalid');
                else {
                    $(elem).removeClass('is-invalid');
                    $(elem).addClass('is-valid');
                    data_val = parseFloat(data_val);
                }
            } else {
                $(elem).removeClass('is-invalid');
                $(elem).addClass('is-valid');
            }
        } else if (data_type=='bool') {
            if(data_val!='true' && data_val!='false' && !$(elem).prop('disabled')) $(elem).addClass('is-invalid');
            else {
                data_val = data_val=='true';
                $(elem).removeClass('is-invalid');
                $(elem).addClass('is-valid');
            }
        } else if (data_type=='dict') {
            data_val = data_val ? data_val : '';
            if(data_val.indexOf(' ')>=0) $(elem).addClass('is-invalid');
            else {
                $(elem).removeClass('is-invalid');
                $(elem).addClass('is-valid');
            }
        } else if (data_type=='text') {
            $(elem).removeClass('is-invalid');
            $(elem).addClass('is-valid');
        } else {
            $(elem).removeClass('is-invalid');
            $(elem).addClass('is-valid');
        }
        if(data_multi=='true' || data_type=='dict') {
            if (data_type=='dict') {
                if(!opt[data_name]) {
                    opt[data_name] = {};
                    dict_buf[data_name] = {};
                }
                if(data_index%2==0) dict_buf[data_name]['key'] = data_val;
                else if (dict_buf[data_name]['key']) {
                    opt[data_name][dict_buf[data_name]['key']] = data_val;
                    delete dict_buf[data_name]['key'];
                }
            } else {
                if(!opt[data_name]) opt[data_name] = [];
                if(data_val && data_val!='') opt[data_name].push(data_val);
                else if(data_val==false) opt[data_name].push(data_val);
            }
        } else {
            if(data_val && data_val!='') opt[data_name] = data_val;
            else if(data_val==false) opt[data_name] = data_val;
        }
    });
    return [title, opt];
}
/**
 * テキスト翻訳を処理する
 * @param {Array<string>} words - 翻訳対象のテキストの配列
 * @param {boolean} nosave - 翻訳結果を保存しないかどうか
 * @param {string} llmname - 使用するLLM設定の名前(省略可能)
 * @returns {Promise<Object>}
 */
cmdbox.translation = async (words, nosave, llmname) => {
    if (!words || words.length <= 0) return words;
    const targetLang = await cmdbox.getUserLanguage();
    const cache_res = {};
    if (cmdbox.translation_cache[targetLang]) {
        const to_translate = [];
        const cache = cmdbox.translation_cache[targetLang];
        // cacheにある翻訳結果を優先的に使用し、ないものだけ翻訳する
        words.forEach(word => {
            if (cache[word]) cache_res[word] = cache[word];
            else to_translate.push(word);
        });
        if (to_translate.length <= 0) return cache_res;
        words = to_translate;
    }
    let res = await cmdbox.callcmd('llm', 'translation', {
        llmname: llmname?llmname:'',
        words: words,
        target_lang: targetLang,
        nosave: nosave ? true : false,
        timeout: 60
    }, undefined, undefined, undefined, false, true, false);
    if (!res) return words;
    if (Array.isArray(res) && res.length > 0) res = res[0];
    if (!res['success'] || !res['success']['data']) return words;
    // 翻訳結果をキャッシュに保存
    if (!cmdbox.translation_cache[targetLang]) cmdbox.translation_cache[targetLang] = {};
    Object.assign(cmdbox.translation_cache[targetLang], res['success']['data']);
    const ret = Object.assign(res['success']['data'], cache_res);
    return ret;
}
cmdbox.translation_cache = {};
/**
 * 多言語対応のためのテキスト翻訳を処理する
 * @param {$} target - 翻訳対象の要素を含む祖先要素。指定しない場合は全ての.i18nクラスを対象とする
 * @param {bool} nosave - 翻訳結果を保存しないかどうか
 * @param {string} llmname - 使用するLLM設定の名前(省略可能)
 * @returns {Promise<void>}
 */
cmdbox.process_i18n = async (target, nosave, llmname) => {
    const targetElems = target ? $(target).find('.i18n') : $('.i18n');
    const words = [];
    targetElems.each((i, elem) => {
        const elm = $(elem);
        const text = elm.attr('data-i18n')?elm.attr('data-i18n'):elm.text().trim();
        if (!text) return;
        !elm.attr('data-i18n') && elm.attr('data-i18n', text);
        words.push(text);
    });
    if (words.length <= 0) return;
    cmdbox.translation(words, nosave, llmname).then((data) => {
        targetElems.each((i, elem) => {
            const elm = $(elem);
            let text = elm.attr('data-i18n');
            if (text && data[text]) elm.text(data[text]);
        });
    });
}
/**
 * 多言語対応のための属性翻訳を処理する
 * @param {Array<string>} attr_names 翻訳対象の属性名
 * @param {$} target 翻訳対象の要素を含む祖先要素。指定しない場合は全ての.i18n_attrクラスを対象とする
 * @param {bool} nosave 翻訳結果を保存しないかどうか
 * @param {string} llmname 使用するLLM設定の名前(省略可能)
 * @returns {Promise<void>}
 */
cmdbox.process_attr_i18n = async (attr_names, target, nosave, llmname) => {
    if (!attr_names || attr_names.length <= 0) return;
    const targetElems = target ? $(target).find('.i18n_attr') : $('.i18n_attr');
    const words = [];
    targetElems.each((i, elem) => {
        const elm = $(elem);
        attr_names.forEach(attrname => {
            const text = elm.attr(`data-i18n-${attrname}`)?elm.attr(`data-i18n-${attrname}`):elm.attr(attrname);
            if (!text) return;
            !elm.attr(`data-i18n-${attrname}`) && elm.attr(`data-i18n-${attrname}`, text);
            words.push(text);
        });
    });
    if (words.length <= 0) return;
    cmdbox.translation(words, nosave, llmname).then((data) => {
        targetElems.each((i, elem) => {
            const elm = $(elem);
            attr_names.forEach(attrname => {
                let text = elm.attr(`data-i18n-${attrname}`);
                if (text && data[text]) elm.attr(attrname, data[text]);
            });
        });
    });
}
/**
 * URLを短縮化したものを返す
 * @param {string} url 短縮化したいURL
 * @param {number} period 短縮化URLの有効期限(秒数)
 * @returns {Promise<string>} 短縮化されたURL
 */
cmdbox.add_url = async (url, period=600) => {
    const target_url = URL.parse(url);
    const ctx_Path_mt = document.cookie.match(/context_path="?([^;"]+)"?/);
    const ctx_Path = ctx_Path_mt && ctx_Path_mt.length>0 ? ctx_Path_mt[1] : '/';
    const base_url = `${window.location.origin}${ctx_Path}`;
    const res = await cmdbox.sv_exec_cmd({mode:'url',cmd:'add',target_url:url,base_url:base_url,period:period});
    if (!res || !res.success || !res.success.data || !res.success.data.short_url) {
        cmdbox.message(res, true, true);
        return;
    }
    const gen_url = `${res.success.data.short_url}`;
    return gen_url;
}
/**
 * 監査ログを書き込みます。
 * @param {string} audit_type 監査の種類
 * @param {string} clmsg_src メッセージの発生源
 * @param {string} clmsg_title メッセージタイトル
 * @param {Object} clmsg_body メッセージの本文
 * @param {Array} clmsg_tag メッセージのタグ
 * @returns {Promise<Object>}
 */
cmdbox.audit_write = async (audit_type, clmsg_src, clmsg_title, clmsg_body={}, clmsg_tag=[]) => {
    try {
        return fetch('audit/write', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({audit_type:audit_type, clmsg_src:clmsg_src, clmsg_title:clmsg_title, clmsg_body:clmsg_body, clmsg_tag:clmsg_tag})
        }).then(response => response.json()).catch((e) => {
            console.warn(e);
            return {'warn': e.toString()};
        });
    } catch (e) {
        console.warn(e);
        return {'warn': e.toString()};
    }
};
/**
 * SHA-256 ハッシュを計算する
 * @param {string} data ハッシュ化したい文字列
 * @returns {Promise<string>} ハッシュ値（16進数）
 */
cmdbox.hash = async (data) => {
    const msgUint8 = new TextEncoder().encode(data);
    const hashBuffer = await crypto.subtle.digest('SHA-256', msgUint8);
    const hashArray = Array.from(new Uint8Array(hashBuffer));
    const hashHex = hashArray.map(b => b.toString(16).padStart(2, '0')).join('');
    return hashHex;
};
/**
 * すべてのBootstrapモーダルが開かれた時にcmdbox.audit_writeを呼び出す
 * Bootstrap内部の処理に差し込むことで、動的に生成されるモーダルにも対応
 */
if (typeof bootstrap !== 'undefined' && bootstrap.Modal) {
    const originalShow = bootstrap.Modal.prototype.show;
    bootstrap.Modal.prototype.show = function(...args) {
        // 元のshow()を呼び出す
        originalShow.apply(this, args);
        // モーダルが完全に開かれたときにaudit_writeを実行
        const handleShown = async () => {
            const modalId = this._element.id || 'unnamed_modal';
            const modalTitle = $(this._element).find('.modal-title').text() || modalId;
            await cmdbox.audit_write('user', window.location.pathname, `Modal_${modalTitle?modalTitle.trim():modalId}`, 
                {modal_id: modalId});
            this._element.removeEventListener('shown.bs.modal', handleShown);
        };
        this._element.addEventListener('shown.bs.modal', handleShown);
    };
}

// jQuery プラグイン形式でも対応（互換性のため）
if (typeof $ !== 'undefined') {
    const originalModalFn = $.fn.modal;
    $.fn.modal = function(...args) {
        const option = args[0];
        // 元のmodal()を呼び出す
        const result = originalModalFn.apply(this, args);
        // show オプションの場合、audit_writeを呼び出す
        if (option === 'show' || (typeof option === 'object' && option.show !== false)) {
            const self = this;
            this.one('shown.bs.modal', async function() {
                const modalId = $(self).attr('id') || 'unnamed_modal';
                const modalTitle = $(self).find('.modal-title').text() || modalId;
                await cmdbox.audit_write('user', window.location.pathname, `Modal_${modalTitle?modalTitle.trim():modalId}`, 
                    {modal_id: modalId});
            });
        }
        return result;
    };
}