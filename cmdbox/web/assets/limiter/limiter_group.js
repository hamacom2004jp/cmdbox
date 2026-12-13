const limiter_group_page = {};

/**
 * 現在のスコープを取得
 */
limiter_group_page.get_scope = () => {
    const scope = $('#scope_select').val();
    return scope || 'server';
};

/**
 * グループ編集モーダルを生成（未作成時）
 */
limiter_group_page.ensure_modal = () => {
    if ($('#lmtgrp_modal').length > 0) return;
    const modal_html = `
    <div id="lmtgrp_modal" class="modal fade" tabindex="-1">
        <div class="modal-dialog modal-lg">
            <div class="modal-content novalidate">
                <div class="modal-header doc-header">
                    <h5 class="modal-title glow-text-cyan system-font i18n">Limiter Group Settings</h5>
                    <button type="button" class="btn btn-sf-icon btn_window_stack"><i class="fa-regular fa-window-restore"></i></button>
                    <button type="button" class="btn btn-sf-icon btn_window"><i class="fa-regular fa-window-maximize"></i></button>
                    <button type="button" class="btn btn-sf-icon" data-bs-dismiss="modal" aria-label="Close"><i class="fas fa-times fa-lg"></i></button>
                </div>
                <div class="modal-body" style="max-height:70vh;overflow-y:auto;">
                    <form id="lmtgrp_form_content" class="row"></form>
                </div>
                <div class="modal-footer">
                    <button id="cmd_lmtgrp_del" type="button" class="btn btn-outline-danger d-none me-auto i18n">Delete</button>
                    <button type="button" class="btn btn-outline-secondary i18n" data-bs-dismiss="modal">Close</button>
                    <button id="cmd_lmtgrp_save" type="button" class="btn btn-outline-success i18n">Save</button>
                </div>
            </div>
        </div>
    </div>`;
    $('body').append(modal_html);
    const modal = $('#lmtgrp_modal');
    modal.find('#cmd_lmtgrp_save').off('click').on('click', () => limiter_group_page.save_group_from_form());
    modal.find('#cmd_lmtgrp_del').off('click').on('click', () => limiter_group_page.delete_group_from_modal());
    cmdbox.init_modal_button();
    cmdbox.modal_draggable(modal);
};

/**
 * group_save のフォーム定義を取得
 */
limiter_group_page.get_group_form_def = async () => {
    const opts = await cmdbox.get_cmd_choices('limiter', 'group_save');
    const vform_names = ['lmtgrp_name', 'limiter_names', 'scope'];
    return opts.filter(o => vform_names.includes(o.opt));
};

/**
 * グループ編集フォームを構築
 */
limiter_group_page.build_group_form = async () => {
    limiter_group_page.ensure_modal();
    const form = $('#lmtgrp_form_content');
    form.empty();
    form.append('<input type="hidden" name="save_mode" value="update">');
    const defs = await limiter_group_page.get_group_form_def();
    const modal = $('#lmtgrp_modal');
    defs.forEach((row, i) => {
        cmdbox.add_form_func(i, modal, form, row, null);
    });
};

/**
 * フォームから limiter_names を配列で取得
 */
limiter_group_page.get_form_limiter_names = () => {
    const names = [];
    $('#lmtgrp_form_content').find('[name="limiter_names"]').each((_, elm) => {
        const v = ($(elm).val() || '').trim();
        if (v) names.push(v);
    });
    return [...new Set(names)];
};

/**
 * リミッターグループ一覧を取得
 */
limiter_group_page.list_groups = async (kwd = null, scope = null) => {
    const payload = {
        mode: 'limiter',
        cmd: 'group_list',
        kwd: kwd,
        scope: scope || limiter_group_page.get_scope(),
        cache_clear: true,
    };
    const res = await cmdbox.sv_exec_cmd(payload);
    const data_list = Array.isArray(res) ? res : [res];
    const first = data_list[0];
    if (!first || !first.success || !Array.isArray(first.success.data)) {
        if (first && first.warn) return [];
        throw new Error('Failed to load limiter groups.');
    }
    return first.success.data;
};

/**
 * リミッターグループ1件を取得
 */
limiter_group_page.load_group = async (lmtgrp_name, scope = null) => {
    const payload = {
        mode: 'limiter',
        cmd: 'group_load',
        lmtgrp_name: lmtgrp_name,
        scope: scope || limiter_group_page.get_scope(),
    };
    const res = await cmdbox.sv_exec_cmd(payload);
    const data_list = Array.isArray(res) ? res : [res];
    const first = data_list[0];
    if (!first || !first.success) {
        throw new Error(first && first.warn ? first.warn : 'Failed to load limiter group.');
    }
    return first.success.data || {};
};

/**
 * リミッターグループを保存
 */
limiter_group_page.save_group = async (group_data) => {
    const names = Array.isArray(group_data.limiter_names)
        ? group_data.limiter_names
        : (group_data.limiter_names ? [group_data.limiter_names] : []);

    const payload = {
        mode: 'limiter',
        cmd: 'group_save',
        lmtgrp_name: group_data.lmtgrp_name,
        limiter_names: names,
        scope: group_data.scope || limiter_group_page.get_scope(),
        save_mode: group_data.save_mode || 'update',
    };

    const res = await cmdbox.sv_exec_cmd(payload);
    const data_list = Array.isArray(res) ? res : [res];
    const first = data_list[0];
    if (!first || !first.success) {
        throw new Error(first && first.warn ? first.warn : 'Failed to save limiter group.');
    }
    return first.success;
};

/**
 * フォーム入力内容で保存
 */
limiter_group_page.save_group_from_form = async () => {
    const form = $('#lmtgrp_form_content');
    const lmtgrp_name = (form.find('[name="lmtgrp_name"]').val() || '').trim();
    const scope = (form.find('[name="scope"]').val() || limiter_group_page.get_scope()).trim();
    const save_mode = (form.find('[name="save_mode"]').val() || 'update').trim();
    const limiter_names = limiter_group_page.get_form_limiter_names();

    if (!lmtgrp_name) {
        cmdbox.message({ warn: 'lmtgrp_name is required.' }, true, true);
        return;
    }
    if (limiter_names.length === 0) {
        cmdbox.message({ warn: 'limiter_names is required.' }, true, true);
        return;
    }

    cmdbox.show_loading();
    try {
        await limiter_group_page.save_group({ lmtgrp_name, limiter_names, scope, save_mode });
        $('#lmtgrp_modal').modal('hide');
        await limiter_group_page.refresh_all();
    } catch (e) {
        cmdbox.message({ warn: String(e.message || e) }, true, true);
    } finally {
        cmdbox.hide_loading();
    }
};

/**
 * リミッターグループを削除
 */
limiter_group_page.delete_group = async (lmtgrp_name, scope = null) => {
    const payload = {
        mode: 'limiter',
        cmd: 'group_del',
        lmtgrp_name: lmtgrp_name,
        scope: scope || limiter_group_page.get_scope(),
    };

    const res = await cmdbox.sv_exec_cmd(payload);
    const data_list = Array.isArray(res) ? res : [res];
    const first = data_list[0];
    if (!first || !first.success) {
        throw new Error(first && first.warn ? first.warn : 'Failed to delete limiter group.');
    }
    return first.success;
};

/**
 * モーダル上のグループを削除
 */
limiter_group_page.delete_group_from_modal = async () => {
    const name = ($('#lmtgrp_form_content').find('[name="lmtgrp_name"]').val() || '').trim();
    if (!name) {
        cmdbox.message({ warn: 'lmtgrp_name is required.' }, true, true);
        return;
    }
    cmdbox.show_loading();
    try {
        await limiter_group_page.delete_group(name, limiter_group_page.get_scope());
        $('#lmtgrp_modal').modal('hide');
        await limiter_group_page.refresh_all();
    } catch (e) {
        cmdbox.message({ warn: String(e.message || e) }, true, true);
    } finally {
        cmdbox.hide_loading();
    }
};

/**
 * 編集モーダルを開く
 */
limiter_group_page.open_edit_modal = async (name = null) => {
    limiter_group_page.ensure_modal();
    const modal = $('#lmtgrp_modal');

    cmdbox.show_loading();
    try {
        await limiter_group_page.build_group_form();
        const form = $('#lmtgrp_form_content');
        const btn_del = $('#cmd_lmtgrp_del');

        form.find('[name="scope"]').val(limiter_group_page.get_scope());
        btn_del.addClass('d-none');

        if (!name) {
            modal.find('.modal-title').text('New Limiter Group');
            form.find('[name="save_mode"]').val('add');
        } else {
            modal.find('.modal-title').text(`Edit Limiter Group: ${name}`);
            const cfg = await limiter_group_page.load_group(name, limiter_group_page.get_scope());
            form.find('[name="lmtgrp_name"]').prop('readonly', true).val(cfg.lmtgrp_name || name);
            form.find('[name="scope"]').val(cfg.scope || limiter_group_page.get_scope());
            form.find('[name="save_mode"]').val('update');

            const names = Array.isArray(cfg.limiter_names) ? cfg.limiter_names : [];
            let lms = form.find('[name="limiter_names"]');
            while (lms.length < names.length) {
                const add_btn = lms.last().closest('.input-group').find('.add_buton');
                if (add_btn.length <= 0) break;
                add_btn.first().click();
                lms = form.find('[name="limiter_names"]');
            }
            lms.each((i, e) => {
                if (names.length > i && names[i]) $(e).val(names[i]);
            });

            btn_del.removeClass('d-none');
        }

        cmdbox.process_i18n(modal);
        modal.modal('show');
        modal.find('.choice_show').change();
    } catch (e) {
        cmdbox.message({ warn: String(e.message || e) }, true, true);
    } finally {
        cmdbox.hide_loading();
    }
};

/**
 * グループ一覧を指定要素に描画
 */
limiter_group_page.render_groups = async (selector = '#lmtgrps_area') => {
    const area = $(selector);
    if (area.length === 0) return;

    area.empty();
    let groups = [];
    try {
        groups = await limiter_group_page.list_groups(null, limiter_group_page.get_scope());
    } catch (e) {
        area.append(`<div class="text-danger small">${String(e.message || e)}</div>`);
        return;
    }

    if (!groups || groups.length === 0) {
        area.append('<div class="col-12 text-muted p-3 i18n">No limiter groups found.</div>');
        cmdbox.process_i18n(area, true);
        return;
    }

    groups.forEach((g) => {
        const names = Array.isArray(g.limiter_names) ? g.limiter_names : [];
        const card = $(
            `<div class="col-12 col-md-6 col-xl-4">
                <div class="card h-100 border-start border-4" style="border-left-color:var(--bs-info)!important;">
                    <div class="doc-header d-flex align-items-center gap-2">
                        <strong>${g.name || '-'}</strong>
                        <span class="badge bg-secondary ms-auto">${g.limiter_count || names.length}</span>
                    </div>
                    <div class="card-body p-2">
                        <div class="d-flex justify-content-between mb-2">
                            <small class="text-secondary i18n">Limiters</small>
                            <small class="text-info">${names.join(', ')}</small>
                        </div>
                        <div class="d-flex gap-2">
                            <button type="button" class="btn btn-sm btn-outline-danger btn-lmtgrp-del i18n">Delete</button>
                            <button type="button" class="btn btn-sm btn-outline-info btn-lmtgrp-edit i18n">Edit</button>
                        </div>
                    </div>
                </div>
            </div>`
        );

        card.find('.btn-lmtgrp-edit').on('click', () => limiter_group_page.open_edit_modal(g.name));
        card.find('.btn-lmtgrp-del').on('click', async () => {
            cmdbox.show_loading();
            try {
                await limiter_group_page.delete_group(g.name, limiter_group_page.get_scope());
                await limiter_group_page.refresh_all();
            } catch (e) {
                cmdbox.message({ warn: String(e.message || e) }, true, true);
            } finally {
                cmdbox.hide_loading();
            }
        });

        area.append(card);
    });

    cmdbox.process_i18n(area, true);
};

/**
 * グループ一覧を再読込
 */
limiter_group_page.refresh_all = async () => {
    await limiter_group_page.render_groups('#lmtgrps_area');
};
