const license_page = {};

license_page.showCommandError = (result) => {
    const message = result.warn || result.error || 'Command failed.';
    cmdbox.message({ error: message }, true, true);
};

license_page.toggleSidebar = () => {
    const expanded = $('#navSidebar').toggleClass('expanded').hasClass('expanded');
    $('body').toggleClass('status-sidebar-expanded', expanded);
};

license_page.showTab = (tab) => {
    $('[data-license-tab]').removeClass('active');
    $(`[data-license-tab="${tab}"]`).addClass('active');
    $('.menu-content').removeClass('active');
    $(`#license_${tab}`).addClass('active');
};

license_page.loadLicense = async () => {
    const response = await fetch('this_license', { method: 'GET' });
    if (!response.ok) throw new Error(`${response.status}: ${response.statusText}`);

    const lines = await response.json();
    const container = $('#license_this_rows').empty();
    lines.forEach((line, index) => {
        const element = $('<div>').text(line);
        if (index === 0) element.addClass('text-body-emphasis mb-2');
        else if (index === 1) element.addClass('text-body-emphasis fw-bold mb-2');
        else element.addClass('ms-4 mb-1');
        container.append(element);
    });
};

license_page.renderSavedLicenses = (data) => {
    const body = $('#license_saved_rows').empty();

    data.forEach((item) => {
        const tr = $('<tr></tr>');
        tr.append($('<td></td>').text(item.license_name || '-'));
        tr.append($('<td></td>').text(item.license_title || '-'));
        tr.append($('<td></td>').text(item.license_type || '-'));

        const actions = $('<td></td>').addClass('text-end text-nowrap');
        actions.append($('<button type="button" class="btn btn-outline-info btn-sm me-1"><i class="fas fa-eye"></i><span class="i18n ms-1">View</span></button>')
            .on('click', () => license_page.loadLicenseDetail(item.license_name)));
        actions.append($('<button type="button" class="btn btn-outline-danger btn-sm"><i class="fas fa-trash"></i><span class="i18n ms-1">Delete</span></button>')
            .on('click', () => license_page.deleteLicense(item.license_name)));
        tr.append(actions);
        body.append(tr);
    });

    if (!data.length) {
        body.append($('<tr><td colspan="4" class="text-center text-body-secondary py-4">No licenses found.</td></tr>'));
    }
};

license_page.loadSavedLicenses = async (kwd = '') => {
    $('#loading').removeClass('d-none');
    try {
        const result = await cmdbox.sv_exec_cmd({
            mode: 'license',
            cmd: 'list',
            kwd: kwd || null
        });

        if (result.warn) {
            license_page.showCommandError(result);
            return;
        }

        const success = result.success || {};
        const data = success.data || [];
        $('#license_saved_msg').text(success.msg || `${data.length} license(s).`);
        license_page.renderSavedLicenses(data);
    } finally {
        $('#loading').addClass('d-none');
    }
};

license_page.loadLicenseDetail = async (licenseName) => {
    $('#loading').removeClass('d-none');
    try {
        const result = await cmdbox.sv_exec_cmd({
            mode: 'license',
            cmd: 'load',
            license_name: licenseName
        });

        if (result.warn) {
            license_page.showCommandError(result);
            return;
        }

        $('#license_detail_title').text(licenseName);
        $('#license_detail_content').text(JSON.stringify((result.success || {}).data || {}, null, 2));
        bootstrap.Modal.getOrCreateInstance(document.getElementById('license_detail_modal')).show();
    } finally {
        $('#loading').addClass('d-none');
    }
};

license_page.deleteLicense = async (licenseName) => {
    if (!window.confirm(`Delete license '${licenseName}'?`)) return;

    $('#loading').removeClass('d-none');
    try {
        const result = await cmdbox.sv_exec_cmd({
            mode: 'license',
            cmd: 'del',
            license_name: licenseName
        });

        if (result.warn) {
            license_page.showCommandError(result);
            return;
        }

        cmdbox.message({
            success: (result.success || {}).msg || `License '${licenseName}' deleted.`
        }, true, true);
        await license_page.loadSavedLicenses($('#license_search').val() || '');
    } finally {
        $('#loading').addClass('d-none');
    }
};

license_page.getLicenseFormDef = async () => {
    const opts = await cmdbox.get_cmd_choices('license', 'add');
    const vform_names = ['license_name', 'license_title',
        'license_type', 'license_validity_days', 'encrypt_pass'];
    const ret = opts.filter(o => vform_names.includes(o.opt));
    return ret;
};

license_page.buildLicenseAddForm = async () => {
    const form = $('#license_add_form_content');
    const modal = $('#license_add_modal');
    form.empty();

    const defs = await license_page.getLicenseFormDef();
    defs.forEach((row, index) => {
        cmdbox.add_form_func(index, modal, form, row, null);
    });
    cmdbox.process_i18n(modal);
};

license_page.openAddModal = async () => {
    cmdbox.show_loading();
    try {
        await license_page.buildLicenseAddForm();
        cmdbox.hide_loading();
        $('#license_add_modal').modal('show');
    } catch (error) {
        cmdbox.hide_loading();
        cmdbox.message({ error: error.toString() }, true, true);
    }
};

license_page.collectAddForm = () => {
    const form = $('#license_add_form_content');
    const opt = { mode: 'license', cmd: 'add' };

    form.find('input, select, textarea').each((index, elem) => {
        const $elem = $(elem);
        const name = $elem.attr('name');
        if (!name) return;

        const type = $elem.attr('param_data_type');
        const multi = $elem.attr('param_data_multi');
        const value = $elem.val();

        if (multi === 'true') {
            if (!opt[name]) opt[name] = [];
            if (value) opt[name].push(value);
        } else if (value) {
            opt[name] = type === 'int' ? Number(value) : value;
        }
    });

    return opt;
};

license_page.saveLicense = async () => {
    const opt = license_page.collectAddForm();

    if (!opt.license_name || !opt.license_name.trim()) {
        cmdbox.message({ warn: 'License Name is required.' }, true, true);
        return;
    }

    cmdbox.show_loading();
    try {
        const result = await cmdbox.sv_exec_cmd(opt);
        cmdbox.hide_loading();

        if (result.warn) {
            license_page.showCommandError(result);
            return;
        }

        $('#license_add_modal').modal('hide');
        cmdbox.message({
            success: (result.success || {}).msg || 'License added.'
        }, true, true);
        await license_page.loadSavedLicenses($('#license_search').val() || '');
    } catch (error) {
        cmdbox.hide_loading();
        cmdbox.message({ error: error.toString() }, true, true);
    }
};

license_page.refresh = async () => {
    try {
        await license_page.loadLicense();
    } catch (error) {
        cmdbox.message({ error: error.message }, true, true);
    }
    await license_page.loadSavedLicenses($('#license_search').val() || '');
};

license_page.bindEvents = () => {
    $('#btn_toggle_sidebar').off('click').on('click', license_page.toggleSidebar).click();

    $('[data-license-tab]').off('click').on('click', function () {
        license_page.showTab($(this).attr('data-license-tab'));
    });

    $('#btn_license_refresh').off('click').on('click', license_page.refresh);
    $('#license_search').off('input').on('input', function () {
        license_page.loadSavedLicenses($(this).val() || '');
    });

    $('#btn_license_add').off('click').on('click', license_page.openAddModal);
    $('#cmd_license_add_save').off('click').on('click', license_page.saveLicense);
};

license_page.init = async () => {
    cmdbox.set_logoicon('.navbar-brand');
    cmdbox.copyright();
    cmdbox.init_version_modal();
    cmdbox.init_modal_button();
    cmdbox.init_user_info_menu();

    cmdbox.versions().then((versions) => {
        $('#appid_version').html(`${versions['title']}-${versions['version']}`);
    });

    license_page.bindEvents();
    await cmdbox.get_server_opt(true, $('.filer_form'));
    await license_page.refresh();
    setTimeout(() => cmdbox.process_i18n(), 100);
};

$(() => {
    license_page.init();
});
