const notice_page = {};

notice_page.notice_list = [];
notice_page.notice_current_id = null;

/**
 * datetime文字列をdatetime-local入力用の文字列へ変換する
 * @param {string} s - datetime文字列
 * @returns {string} datetime-local入力用の文字列
 */
notice_page.to_dt_local = (s) => {
    if (!s) return '';
    return `${s}`.replace(' ', 'T').substring(0, 19);
};

/**
 * noticeコマンドを実行し、成功時の先頭レスポンスを返す
 * @param {object} opt - コマンド実行オプション
 * @returns {object|null} 成功時の先頭レスポンス、失敗時はnull
 */
notice_page.exec = async (opt) => {
    const res = await cmdbox.sv_exec_cmd(opt);
    if (!res) {
        cmdbox.message({ warn: 'No response from server.' }, true, true);
        return null;
    }
    const item = Array.isArray(res) ? res[0] : res;
    if (!item || !item.success) {
        cmdbox.message(res, true, true);
        return null;
    }
    return item;
};

/**
 * お知らせ保存フォームの表示項目定義を取得する
 * @returns {Promise<Array<object>>} 表示対象の項目定義配列
 */
notice_page.get_notice_form_def = async () => {
    const opts = await cmdbox.get_cmd_choices('notice', 'save');
    const vform_names = [
        'notice_id', 'notice_title', 'notice_type', 'notice_short', 'notice_content', 'notice_attachments',
        'notice_from', 'display_start', 'display_end', 'display_log', 'display_type',
        'target_groups', 'target_users', 'source_groups'
    ];
    return opts.filter((o) => vform_names.includes(o.opt));
};

/**
 * お知らせログ追加フォームの表示項目定義を取得する
 * @returns {Promise<Array<object>>} 表示対象の項目定義配列
 */
notice_page.get_notice_log_form_def = async () => {
    const opts = await cmdbox.get_cmd_choices('notice', 'log_add');
    const vform_names = ['user_id', 'group_name', 'action', 'displayed_at'];
    return opts.filter((o) => vform_names.includes(o.opt));
};

/**
 * お知らせ編集モーダルのフォームを動的に構築する
 * @returns {Promise<void>}
 */
notice_page.build_notice_form = async () => {
    const form = $('#notice_form_content');
    form.empty();
    form.append('<input type="hidden" name="save_mode" value="update">');
    const defs = await notice_page.get_notice_form_def();
    const modal = $('#notice_modal');
    defs.forEach((row, i) => {
        cmdbox.add_form_func(i, modal, form, row, null);
    });
};

/**
 * お知らせログ追加フォームを動的に構築する
 * @returns {Promise<void>}
 */
notice_page.build_notice_log_form = async () => {
    const form = $('#notice_log_form');
    form.empty();
    const defs = await notice_page.get_notice_log_form_def();
    const modal = $('#main_container');
    defs.forEach((row, i) => {
        cmdbox.add_form_func(i, modal, form, row, null, 6, 6);
    });
};

/**
 * 複数入力項目を値の件数分用意して設定する
 * @param {jQuery} form 対象フォーム
 * @param {string} key 入力項目名
 * @param {Array<string>} values 設定する値の配列
 * @returns {void}
 */
notice_page.ensure_multi_inputs = (form, key, values) => {
    if (!Array.isArray(values) || values.length === 0) return;
    for (let i = 0; i < values.length; i++) {
        if (i > 0) {
            const add_btn = form.find(`[name="${key}"]`).last().parent().find('.add_buton');
            if (add_btn.length > 0) add_btn.first().click();
        }
        form.find(`[name="${key}"]`).eq(i).val(values[i]);
    }
};

/**
 * サーバーから取得したお知らせデータをフォームへ反映する
 * @param {jQuery} form 対象フォーム
 * @param {object|null|undefined} data お知らせデータ
 * @returns {void}
 */
notice_page.set_form_data = (form, data) => {
    if (!data) return;
    Object.keys(data).forEach((key) => {
        if (key === 'notice_attachments' || key === 'target_groups' || key === 'target_users' || key === 'source_groups') {
            notice_page.ensure_multi_inputs(form, key, data[key]);
            return;
        }
        const input = form.find(`:input[name="${key}"]`);
        if (input.length === 0) return;
        if (key === 'display_start' || key === 'display_end' || key === 'displayed_at') {
            input.val(notice_page.to_dt_local(data[key]));
        } else {
            input.val(data[key]);
        }
    });
};

/**
 * フォーム入力値をサーバーへ送信可能なオブジェクトへ変換する
 * @param {jQuery} form 対象フォーム
 * @returns {object} フォーム入力データ
 */
notice_page.get_form_data = (form) => {
    const data = {};
    const dict_buf = {};

    form.find('input, select, textarea').each((i, elem) => {
        const $elem = $(elem);
        const data_name = $elem.attr('name');
        if (!data_name || data_name === 'save_mode') return;

        let data_val = $elem.val();
        const data_type = $elem.attr('param_data_type');
        const data_index = parseInt($elem.attr('param_data_index'));
        const data_multi = $elem.attr('param_data_multi');

        if (data_type === 'dict') {
            if (!data[data_name]) {
                data[data_name] = {};
                dict_buf[data_name] = {};
            }
            if (data_index % 2 === 0) {
                dict_buf[data_name].key = data_val || '';
            } else if (dict_buf[data_name].key) {
                data[data_name][dict_buf[data_name].key] = data_val || '';
                delete dict_buf[data_name].key;
            }
            return;
        }

        if (data_multi === 'true') {
            if (!data[data_name]) data[data_name] = [];
            if (data_val && data_val !== '') data[data_name].push(data_val);
            return;
        }

        if (data_val && data_val !== '') {
            data[data_name] = data_val;
        }
    });

    return data;
};

/**
 * お知らせの新規作成または編集モーダルを開く
 * @param {string|number|null} notice_id 編集対象のお知らせID。省略時は新規作成
 * @returns {Promise<void>}
 */
notice_page.open_edit_modal = async (notice_id = null) => {
    const modal = $('#notice_modal');
    const form = $('#notice_form_content');

    cmdbox.show_loading();
    await notice_page.build_notice_form();

    notice_page.notice_current_id = notice_id;
    modal.find('#cmd_notice_del').addClass('d-none');

    if (!notice_id) {
        modal.find('.modal-title').text('New Notice');
        cmdbox.process_i18n(modal);
        cmdbox.hide_loading();
        modal.modal('show');
        return;
    }

    const ret = await notice_page.exec({ mode: 'notice', cmd: 'load', notice_id: notice_id });
    if (!ret) {
        cmdbox.hide_loading();
        return;
    }

    const data = ret.success.data || {};
    notice_page.set_form_data(form, data);
    modal.find('.modal-title').text(`Edit Notice: ${data.notice_title || notice_id}`);
    modal.find('#cmd_notice_del').removeClass('d-none');

    cmdbox.process_i18n(modal);
    cmdbox.hide_loading();
    modal.modal('show');
};

/**
 * お知らせ一覧をテーブルとして描画する
 * @param {Array<object>|null|undefined} rows お知らせデータ配列
 * @returns {void}
 */
notice_page.render_notices = (rows) => {
    const root = $('#notice_list');
    root.empty();

    if (!rows || rows.length === 0) {
        $('<div class="text-secondary mt-2">No notices</div>').appendTo(root);
        return;
    }

    const table = $('<table class="table table-bordered table-hover"></table>').appendTo(root);
    const thead = $('<thead><tr><th style="width:40px;">-</th><th>notice_id</th><th>notice_title</th><th>notice_type</th><th>display_type</th><th>display_log</th><th>display_start</th><th>display_end</th><th>target_groups</th><th>target_users</th><th>source_groups</th><th>notice_short</th></tr></thead>');
    table.append(thead);
    const tbody = $('<tbody></tbody>').appendTo(table);

    for (const row of rows) {
        const tr = $('<tr></tr>').appendTo(tbody);
        const tdAction = $('<td></td>').appendTo(tr);
        const editBtn = $('<button type="button" class="btn p-0"></button>').appendTo(tdAction);
        editBtn.append('<svg width="24" height="24" fill="currentColor" class="bi bi-plus-lg"><use href="#svg_edit_btn"></use></svg>');
        editBtn.on('click', () => notice_page.open_edit_modal(row.notice_id));

        $('<td></td>').text(row.notice_id || '').appendTo(tr);
        $('<td></td>').text(row.notice_title || '').appendTo(tr);
        $('<td></td>').text(row.notice_type || '').appendTo(tr);
        $('<td></td>').text(row.display_type || '').appendTo(tr);
        $('<td></td>').text(row.display_log || '').appendTo(tr);
        $('<td></td>').text(row.display_start || '').appendTo(tr);
        $('<td></td>').text(row.display_end || '').appendTo(tr);
        $('<td></td>').text(Array.isArray(row.target_groups) ? row.target_groups.join(', ') : '').appendTo(tr);
        $('<td></td>').text(Array.isArray(row.target_users) ? row.target_users.join(', ') : '').appendTo(tr);
        $('<td></td>').text(Array.isArray(row.source_groups) ? row.source_groups.join(', ') : '').appendTo(tr);
        $('<td class="notice-content"></td>').text(row.notice_short || '').appendTo(tr);
    }
};

/**
 * ログ表示対象のnotice_id選択肢を更新する
 * @returns {void}
 */
notice_page.refresh_notice_select = () => {
    const sel = $('#log_notice_id');
    const current = sel.val();
    sel.empty();
    notice_page.notice_list.forEach((n) => {
        $('<option>').val(n.notice_id).text(`${n.notice_id} : ${n.notice_title || ''}`).appendTo(sel);
    });
    if (current) sel.val(current);
    if (!sel.val() && notice_page.notice_list.length > 0) {
        sel.val(notice_page.notice_list[0].notice_id);
    }
};

/**
 * お知らせ一覧をサーバーから取得して描画する
 * @returns {Promise<void>}
 */
notice_page.list_notices = async () => {
    const ret = await notice_page.exec({ mode: 'notice', cmd: 'list', cache_clear: true });
    if (!ret) return;
    notice_page.notice_list = ret.success.data || [];
    notice_page.render_notices(notice_page.notice_list);
    notice_page.refresh_notice_select();
};

/**
 * フォーム入力内容を検証してお知らせを保存する
 * @returns {Promise<void>}
 */
notice_page.save_notice = async () => {
    const form = $('#notice_form_content');
    const data = notice_page.get_form_data(form);

    if (!data.notice_title || !`${data.notice_title}`.trim()) {
        cmdbox.message({ warn: 'notice_title is required.' }, true, true);
        return;
    }

    const payload = {
        mode: 'notice',
        cmd: 'save',
        ...data,
    };

    cmdbox.show_loading();
    const ret = await notice_page.exec(payload);
    cmdbox.hide_loading();
    if (!ret) return;

    $('#notice_modal').modal('hide');
    await notice_page.list_notices();
    await notice_page.list_logs();
    ret?.success?.msg && cmdbox.message(ret.success.msg, true);
};

/**
 * 選択中のお知らせを確認後に削除する
 * @returns {Promise<void>}
 */
notice_page.delete_notice = async () => {
    const form = $('#notice_form_content');
    const notice_id = `${form.find('[name="notice_id"]').val() || ''}`.trim() || notice_page.notice_current_id;
    if (!notice_id) return;

    if (!await cmdbox.confirm('Do you want to delete?', true)) return;

    cmdbox.show_loading();
    const ret = await notice_page.exec({ mode: 'notice', cmd: 'del', notice_id: notice_id });
    cmdbox.hide_loading();
    if (!ret) return;

    $('#notice_modal').modal('hide');
    await notice_page.list_notices();
    await notice_page.list_logs();
    ret?.success?.msg && cmdbox.message(ret.success.msg, true);
};

/**
 * お知らせログ一覧をテーブルとして描画する
 * @param {Array<object>|null|undefined} rows お知らせログデータ配列
 * @returns {void}
 */
notice_page.render_logs = (rows) => {
    const root = $('#notice_log_list');
    root.empty();

    if (!rows || rows.length === 0) {
        $('<div class="text-secondary mt-2">No notice logs</div>').appendTo(root);
        return;
    }

    const table = $('<table class="table table-bordered table-hover"></table>').appendTo(root);
    const thead = $('<thead><tr><th style="width:40px;">-</th><th>log_id</th><th>notice_id</th><th>user_id</th><th>group_name</th><th>action</th><th>displayed_at</th><th>saved_at</th></tr></thead>');
    table.append(thead);
    const tbody = $('<tbody></tbody>').appendTo(table);

    for (const row of rows) {
        const tr = $('<tr></tr>').appendTo(tbody);
        const tdAction = $('<td></td>').appendTo(tr);
        const delBtn = $('<button type="button" class="btn p-0"></button>').appendTo(tdAction);
        delBtn.append('<svg width="24" height="24" fill="currentColor" class="bi bi-plus-lg"><use href="#btn_trash"></use></svg>');
        delBtn.on('click', async () => {
            if (!await cmdbox.confirm('Do you want to delete?', true)) return;
            cmdbox.show_loading();
            const ret = await notice_page.exec({
                mode: 'notice',
                cmd: 'log_del',
                notice_id: row.notice_id,
                log_id: row.log_id,
            });
            cmdbox.hide_loading();
            if (!ret) return;
            await notice_page.list_logs();
            cmdbox.message(ret.success, true);
        });

        $('<td></td>').text(row.log_id || '').appendTo(tr);
        $('<td></td>').text(row.notice_id || '').appendTo(tr);
        $('<td></td>').text(row.user_id || '').appendTo(tr);
        $('<td></td>').text(row.group_name || '').appendTo(tr);
        $('<td></td>').text(row.action || '').appendTo(tr);
        $('<td></td>').text(row.displayed_at || '').appendTo(tr);
        $('<td></td>').text(row.saved_at || '').appendTo(tr);
    }
};

/**
 * 選択中のお知らせのログ一覧を取得して描画する
 * @returns {Promise<void>}
 */
notice_page.list_logs = async () => {
    const notice_id = `${$('#log_notice_id').val() || ''}`.trim();
    if (!notice_id) {
        notice_page.render_logs([]);
        return;
    }

    const ret = await notice_page.exec({ mode: 'notice', cmd: 'log_list', notice_id: notice_id, cache_clear: true });
    if (!ret) return;
    notice_page.render_logs(ret.success.data || []);
};

/**
 * フォーム入力内容を検証してお知らせログを追加する
 * @returns {Promise<void>}
 */
notice_page.add_log = async () => {
    const notice_id = `${$('#log_notice_id').val() || ''}`.trim();
    if (!notice_id) {
        cmdbox.message({ warn: 'notice_id is required.' }, true, true);
        return;
    }

    const form = $('#notice_log_form');
    const data = notice_page.get_form_data(form);
    if (!data.user_id || !`${data.user_id}`.trim()) {
        cmdbox.message({ warn: 'user_id is required.' }, true, true);
        return;
    }

    cmdbox.show_loading();
    const ret = await notice_page.exec({ mode: 'notice', cmd: 'log_add', notice_id: notice_id, ...data });
    cmdbox.hide_loading();
    if (!ret) return;

    form.find(':input[name="user_id"]').val('');
    form.find(':input[name="group_name"]').val('');
    await notice_page.list_logs();
    cmdbox.message(ret.success, true);
};

/**
 * ページ初期化とボタン・選択操作のイベントを設定する
 * @returns {void}
 */
$(() => {
    cmdbox.set_logoicon('.navbar-brand');
    cmdbox.copyright();
    cmdbox.init_version_modal();
    cmdbox.versions().then((versions) => {
        const version_html = `${versions.title}-${versions.version}`;
        $('#appid_version').html(version_html);
    });
    cmdbox.init_modal_button();

    $('#btn_notice_add').on('click', () => notice_page.open_edit_modal(null));
    $('#btn_notice_refresh').on('click', () => notice_page.list_notices());
    $('#cmd_notice_save').on('click', () => notice_page.save_notice());
    $('#cmd_notice_del').on('click', () => notice_page.delete_notice());

    $('#btn_log_refresh').on('click', () => notice_page.list_logs());
    $('#btn_log_add').on('click', () => notice_page.add_log());
    $('#log_notice_id').on('change', () => notice_page.list_logs());

    cmdbox.get_server_opt(true, $('.filer_form')).then(async () => {
        await notice_page.build_notice_log_form();
        await notice_page.list_notices();
        await notice_page.list_logs();
    });

    setTimeout(() => { cmdbox.process_i18n(); }, 100);
});
