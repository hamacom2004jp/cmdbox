const license_page = {};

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
    const response = await fetch('this_license', { method: 'POST' });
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

license_page.downloadCertificate = async () => {
    $('#loading').removeClass('d-none');
    try {
        const result = await cmdbox.sv_exec_cmd({
            mode: 'license',
            cmd: 'cert'
        });
        if (result.warn) {
            cmdbox.message(result, true, true);
            return;
        }

        const certificate = ((result.success || {}).data || {}).certificate;
        if (typeof certificate !== 'string' || certificate.length === 0) {
            cmdbox.message({ warn: 'Certificate data is empty.' }, true, true);
            return;
        }

        const blob = new Blob([certificate], { type: 'application/x-pem-file;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'license.crt';
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    } finally {
        $('#loading').addClass('d-none');
    }
};

license_page.appid = '';

license_page.downloadCurrentLicenseData = async () => {
    $('#loading').removeClass('d-none');
    try {
        const result = await cmdbox.sv_exec_cmd({
            mode: 'license',
            cmd: 'cert'
        });
        if (result.warn) {
            cmdbox.message(result, true, true);
            return;
        }
        const licenseData = ((result.success || {}).data || {}).license_data;
        if (typeof licenseData !== 'string' || licenseData.length === 0) {
            cmdbox.message({ warn: 'License data is empty.' }, true, true);
            return;
        }

        const blob = new Blob([licenseData], { type: 'text/plain;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'license.data';
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    } finally {
        $('#loading').addClass('d-none');
    }
};

license_page.openInstallModal = async () => {
    if (!license_page.appid) {
        cmdbox.message({ warn: 'Application version is unavailable.' }, true, true);
        return;
    }
    const id = `upload_form_${cmdbox.random_string(8)}`;
    cmdbox.prompt(
        { info: 'Select the certificate and license data files to install.' },
        true,
        true,
        ['file', 'file'],
        ['Certificate file', 'License data file'],
        ['', ''],
        12
    ).then(promptResult => {
        if (promptResult.length < 4) {
            cmdbox.message({ warn: 'Certificate file and license data file are required.' }, true, true);
            return;
        }
        const upload_target = $(`<form id="${id}" class="d-none"><input class="filer_scope" type="hidden" value="current"></form>`);
        $('body').append(upload_target);
        cmdbox.show_loading();
        const upload = (svpath, file) => {
            const formData = new FormData();
            formData.append('files', file?.get(0)?.files[0]);
            cmdbox.file_upload(upload_target, svpath, formData, true,
                undefined,
                (target, upath, data) => {
                    if (data != 'upload success') {
                        cmdbox.message(data, true, true);
                        cmdbox.hide_loading();
                        return;
                    }
                    cmdbox.hide_loading();
                    cmdbox.message({ success: 'license files installed.' }, true, true);
                },
                (target, upath, data) => {
                    cmdbox.message(data, true, true);
                    cmdbox.hide_loading();
                }
            );
        };
        const targetRoot = `.${license_page.appid}/`;
        upload(`${targetRoot}license.crt`, promptResult[2]);
        upload(`${targetRoot}license.data`, promptResult[3]);
    }).finally(() => {
        $(`#${id}`).remove();
        cmdbox.hide_loading();
    });
};

license_page.installLicenseFiles = async (certificateFile, licenseDataFile) => {
    try {
        certificateFile = certificateFile.startsWith('/') ? certificateFile.slice(1) : certificateFile;
        licenseDataFile = licenseDataFile.startsWith('/') ? licenseDataFile.slice(1) : licenseDataFile;
        const targetRoot = `.${license_page.appid}/`;
        const certificateResult = await cmdbox.sv_exec_cmd({
            mode: 'client',
            cmd: 'file_upload',
            scope: 'current',
            svpath: `${targetRoot}license.crt`,
            upload_file: certificateFile,
            mkdir: false,
            overwrite: true
        });
        if (certificateResult.warn) {
            cmdbox.message(certificateResult, true, true);
            return;
        }

        const licenseResult = await cmdbox.sv_exec_cmd({
            mode: 'client',
            cmd: 'file_upload',
            scope: 'current',
            svpath: `${targetRoot}license.data`,
            upload_file: licenseDataFile,
            mkdir: false,
            overwrite: true
        });
        if (licenseResult.warn) {
            cmdbox.message(licenseResult, true, true);
            return;
        }

        cmdbox.message({ success: 'License files installed.' }, true, true);
        await license_page.refresh();
    } finally {
        $('#loading').addClass('d-none');
    }
};

license_page.renderSavedLicenses = (data) => {
    const body = $('#license_saved_rows').empty();

    data.forEach((item) => {
        const subjectName = item.subject_name || '-';
        const tr = $('<tr></tr>');
        tr.append($('<td></td>').text(subjectName));
        tr.append($('<td></td>').text(item?.license_type || '-'));
        tr.append($('<td></td>').text(item?.payload?.appcls || '-'));
        tr.append($('<td></td>').text(item?.payload?.ver || '-'));
        tr.append($('<td></td>').text(item?.payload?.period_end?.replace('T', ' ')?.split('+')[0] || '-'));
        tr.append($('<td></td>').text(item?.payload?.activate_dt?.replace('T', ' ')?.split('+')[0] || '-'));

        const actions = $('<td></td>').addClass('text-nowrap');
        actions.append($('<button type="button" class="btn btn-outline-info btn-sm me-1"><i class="fas fa-eye"></i><span class="i18n ms-1">View</span></button>')
            .on('click', () => license_page.loadLicenseDetail(subjectName)));
        actions.append($('<button type="button" class="btn btn-outline-secondary btn-sm me-1"><i class="fas fa-download"></i><span class="i18n ms-1">Download</span></button>')
            .on('click', () => license_page.downloadLicenseData(subjectName)));
        actions.append($('<button type="button" class="btn btn-outline-danger btn-sm"><i class="fas fa-trash"></i><span class="i18n ms-1">Delete</span></button>')
            .on('click', () => license_page.deleteLicense(subjectName)));
        tr.append(actions);
        body.append(tr);
    });

    if (!data.length) {
        body.append($('<tr><td colspan="7" class="text-center text-body-secondary py-4 i18n">No licenses found.</td></tr>'));
    }
};

license_page.downloadLicenseData = async (subjectName) => {
    $('#loading').removeClass('d-none');
    try {
        const result = await cmdbox.sv_exec_cmd({
            mode: 'license',
            cmd: 'load',
            subject_name: subjectName
        });
        if (result.warn) {
            cmdbox.message(result, true, true);
            return;
        }
        const licenseData = ((result.success || {}).data || {}).license;
        if (typeof licenseData !== 'string' || licenseData.length === 0) {
            cmdbox.message({ warn: 'License data is empty.' }, true, true);
            return;
        }
        const blob = new Blob([licenseData], { type: 'text/plain;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `license.data`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    } finally {
        $('#loading').addClass('d-none');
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
            cmdbox.message(result, true, true);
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

license_page.loadLicenseDetail = async (subjectName) => {
    $('#loading').removeClass('d-none');
    try {
        const result = await cmdbox.sv_exec_cmd({
            mode: 'license',
            cmd: 'load',
            subject_name: subjectName
        });
        if (result.warn) {
            cmdbox.message(result, true, true);
            return;
        }
        $('#license_detail_title').text(subjectName);
        $('#license_detail_content').text(JSON.stringify((result.success || {}).data || {}, null, 2));
        bootstrap.Modal.getOrCreateInstance(document.getElementById('license_detail_modal')).show();
    } finally {
        $('#loading').addClass('d-none');
    }
};

license_page.deleteLicense = async (subjectName) => {
    if (!window.confirm(`Delete license '${subjectName}'?`)) return;

    $('#loading').removeClass('d-none');
    try {
        const result = await cmdbox.sv_exec_cmd({
            mode: 'license',
            cmd: 'del',
            subject_name: subjectName
        });

        if (result.warn) {
            cmdbox.message(result, true, true);
            return;
        }

        cmdbox.message({
            success: (result.success || {}).msg || `License '${subjectName}' deleted.`
        }, true, true);
        await license_page.loadSavedLicenses($('#license_search').val() || '');
    } finally {
        $('#loading').addClass('d-none');
    }
};

license_page.getLicenseFormDef = async () => {
    const opts = await cmdbox.get_cmd_choices('license', 'add');
    const vform_names = ['subject_name',
        'license_type', 'license_validity_days', 'license_data'];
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

    if (!opt.subject_name || !opt.subject_name.trim()) {
        cmdbox.message({ warn: 'Subject Name is required.' }, true, true);
        return;
    }

    cmdbox.show_loading();
    try {
        const result = await cmdbox.sv_exec_cmd(opt);
        cmdbox.hide_loading();

        if (result.warn) {
            cmdbox.message(result, true, true);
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
    $('#btn_license_cert_download').off('click').on('click', license_page.downloadCertificate);
    $('#btn_license_data_download').off('click').on('click', license_page.downloadCurrentLicenseData);
    $('#btn_license_install').off('click').on('click', license_page.openInstallModal);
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
        license_page.appid = versions['appid'] || '';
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
