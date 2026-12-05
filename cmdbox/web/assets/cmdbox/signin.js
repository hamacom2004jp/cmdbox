$(() => {
    // カラーモード対応
    cmdbox.change_color_mode(undefined, true);
    // appidを表示
    cmdbox.appid('.signin_title');

    $('.theme-item').off('click').on('click', (event) => {
        $('.theme-item').removeClass('active');
        const elem = $(event.target);
        elem.addClass('active');
        theme = elem.attr('data-bs-theme-value');
        if (theme === 'auto') {
            cmdbox.change_dark_mode(window.matchMedia('(prefers-color-scheme: dark)').matches);
            return;
        }
        localStorage.setItem('color_mode', theme);
        $('html').attr('data-bs-theme', theme);
    });
    const storage_name_key = 'cmdbox-signin-name';
    const storage_password_key = 'cmdbox-signin-password';
    const storage_remember_key = 'cmdbox-signin-remember';
    const storage_totp_name_key = 'cmdbox-signin-totp-name';
    const storage_totp_pass_key = 'cmdbox-signin-totp-pass';
    const selecter_name = '.form-signin .form-signin-name';
    const selecter_password = '.form-signin .form-signin-password';
    const selecter_remember = '.form-signin .form-signin-remember';
    const selecter_totp_name = '.form-totp .form-signin-totp-name';
    const selecter_totp_pass = '.form-totp .form-signin-totp-pass';
    const form_signin = $('.form-signin');
    form_signin.attr('action', location.pathname.replace('/signin', '/dosignin').replace('/dosignin/dosignin', '/dosignin'));
    form_signin.off('submit').on('submit', (event) => {
        const remember = $(selecter_remember).prop('checked');
        if (remember) {
            localStorage.setItem(storage_name_key, $(selecter_name).val());
            localStorage.setItem(storage_password_key, $(selecter_password).val());
            localStorage.setItem(storage_remember_key, remember);
        } else {
            localStorage.removeItem(storage_name_key);
            localStorage.removeItem(storage_password_key);
            localStorage.removeItem(storage_remember_key);
        }
        localStorage.setItem(storage_totp_name_key, $(selecter_name).val());
        localStorage.setItem(storage_totp_pass_key, $(selecter_password).val());
        cmdbox.show_loading();
    });
    const form_totp = $('.form-totp');
    form_totp.attr('action', location.pathname.replace('/signin', '/dosignin').replace('/dosignin/dosignin', '/dosignin'));
    form_totp.off('submit').on('submit', (event) => cmdbox.show_loading());
    const name = localStorage.getItem(storage_name_key);
    const password = localStorage.getItem(storage_password_key);
    const remember = localStorage.getItem(storage_remember_key);
    const totp_name = localStorage.getItem(storage_totp_name_key);
    const totp_pass = localStorage.getItem(storage_totp_pass_key);
    if (name) {
        $(selecter_name).val(name);
    }
    if (password) {
        $(selecter_password).val(password);
    }
    if (remember) {
        $(selecter_remember).prop('checked', true);
    }
    if (totp_name) {
        $(selecter_totp_name).val(totp_name);
    }
    if (totp_pass) {
        $(selecter_totp_pass).val(totp_pass);
    }
    const btn_eye = $('.eye_buton');
    btn_eye.off('click').on('click', (event) => {
        const input = $('.form-signin-password');
        if (input.attr('type') == 'password') {
            input.attr('type', 'text');
            btn_eye.find('use').attr('href', '#svg_eye_btn');
        } else {
            input.attr('type', 'password');
            btn_eye.find('use').attr('href', '#svg_eyeslash_btn');
        }
    });
    const btn_google = $('.btn-google');
    const btn_github = $('.btn-github');
    const btn_azure = $('.btn-azure');
    const btn_saml_azure = $('.btn-saml-azure');
    const btn_backto_signin = $('.btn-backto-signin');
    btn_google.off('click').on('click', async (event) => {
        const path = window.location.pathname.replace('/signin', '');
        window.location.href = `${ctx_path()}oauth2/google${path}?n=${cmdbox.random_string(8)}`;
    });
    btn_github.off('click').on('click', async (event) => {
        const path = window.location.pathname.replace('/signin', '');
        window.location.href = `${ctx_path()}oauth2/github${path}?n=${cmdbox.random_string(8)}`;
    });
    btn_azure.off('click').on('click', async (event) => {
        const path = window.location.pathname.replace('/signin', '');
        window.location.href = `${ctx_path()}oauth2/azure${path}?n=${cmdbox.random_string(8)}`;
    });
    btn_saml_azure.off('click').on('click', async (event) => {
        const path = window.location.pathname.replace('/signin', '');
        window.location.href = `${ctx_path()}saml/azure${path}?n=${cmdbox.random_string(8)}`;
    });
    btn_backto_signin.off('click').on('click', (event) => {
        $('.form-totp').hide();
        $('.form-signin').show();
    });
    oauth2_enabled().then((res) => {
        if (res.google) btn_google.show();
        else btn_google.hide();
        if (res.github) btn_github.show();
        else btn_github.hide();
        if (res.azure) btn_azure.show();
        else btn_azure.hide();
    });
    saml_enabled().then((res) => {
        if (res.azure) btn_saml_azure.show();
        else btn_saml_azure.hide();
    });
    process_i18n();
});
const get_client_data = async () => {
    const res = await fetch('gui/get_client_data', {method: 'GET'});
    return await res.text();
}
const oauth2_enabled = async () => {
    const res = await fetch(`${ctx_path()}oauth2/enabled`, {method: 'GET'});
    return await res.json();
}
const saml_enabled = async () => {
    const res = await fetch(`${ctx_path()}saml/enabled`, {method: 'GET'});
    return await res.json();
}
const ctx_path = () => {
    const cur_path = window.location.pathname;
    if (cur_path.indexOf('dosignin') >= 0) {
        return cur_path.slice(0, cur_path.indexOf('dosignin'));
    }
    else if (cur_path.indexOf('signin') >= 0) {
        return cur_path.slice(0, cur_path.indexOf('signin'));
    }
    return '';
}
const translation = async (words, target_lang) => {
    if (!words || words.length <= 0) return words;
    const form = new FormData();
    form.append('words', JSON.stringify(words));
    const res = await fetch(`${ctx_path()}signin_translation/${target_lang}`, {
        method: 'POST',
        body: form
    });
    const ret = await res.json();
    if (!ret || !ret.success || !ret.success.data) {
        console.error('translation error:', ret);
        window.alert('translation error: ' + JSON.stringify(ret));
        return ret;
    }
    return ret && ret.success && ret.success.data || ret;
}
const process_i18n = async (target_lang) => {
    if (target_lang) {
        localStorage.setItem('cmdbox-signin-lang', target_lang);
    } else {
        target_lang = localStorage.getItem('cmdbox-signin-lang');
    }
    if (!target_lang) return;
    cmdbox.show_loading();
    const targetElems = $('.i18n');
    const words = [];
    targetElems.each((i, elem) => {
        const elm = $(elem);
        const text = elm.attr('data-i18n')?elm.attr('data-i18n'):elm.text().trim();
        if (!text) return;
        !elm.attr('data-i18n') && elm.attr('data-i18n', text);
        words.push(text);
    });
    if (words.length <= 0) {
        cmdbox.hide_loading();
        return;
    }
    translation(words, target_lang).then((data) => {
        targetElems.each((i, elem) => {
            const elm = $(elem);
            const text = elm.attr('data-i18n');
            if (text && data[text]) elm.text(data[text]);
        });
    }).finally(() => {
        cmdbox.hide_loading();
    });
}