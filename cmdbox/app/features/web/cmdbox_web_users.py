from cmdbox.app import feature
from cmdbox.app.features.cli import cmdbox_web_totp_list
from cmdbox.app.web import Web
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.responses import HTMLResponse
from typing import Dict, Any, Optional
import logging


class Users(feature.WebFeature):
    def __init__(self, appcls, ver, language:str=None):
        super().__init__(appcls, ver, language)
        self.totp_list = cmdbox_web_totp_list.WebTotpList(appcls, ver, language)

    def route(self, web:Web, app:FastAPI) -> None:
        """
        webモードのルーティングを設定します

        Args:
            web (Web): Webオブジェクト
            app (FastAPI): FastAPIオブジェクト
        """
        ondemand_load = web.logger.level == logging.DEBUG
        self.users_html = web.doc_root / 'assets' / 'cmdbox' / 'users.html'
        if not ondemand_load:
            if self.users_html is not None:
                if not self.users_html.is_file():
                    raise FileNotFoundError(f'users_html is not found. ({self.users_html})')
                with open(self.users_html, 'r', encoding='utf-8') as f:
                    self.users_html_data = f.read()

        @app.get('/users', response_class=HTMLResponse, responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        @app.post('/users', response_class=HTMLResponse, responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def users(req:Request, res:Response):
            signin = web.signin.check_signin(req, res)
            if signin is not None:
                return signin
            em, headers = self.etag(web, req, str(self.users_html.stat().st_mtime_ns))
            if em:
                return Response(status_code=304, headers=headers)
            if ondemand_load:
                if not self.users_html.is_file():
                    raise HTTPException(status_code=404, detail=f'users_html is not found. ({self.users_html})')
                with open(self.users_html, 'r', encoding='utf-8') as f:
                    web.options.audit_exec(req, res, web)
                    return HTMLResponse(f.read(), headers=headers)
            else:
                web.options.audit_exec(req, res, web)
                return HTMLResponse(self.users_html_data, headers=headers)

        @app.get('/users/list', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def users_list(req:Request, res:Response):
            return await self.users_list(web, req, res)

        @app.post('/users/add', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def users_add(req:Request, res:Response):
            return await self.users_add(web, req, res)

        @app.post('/users/edit', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def users_edit(req:Request, res:Response):
            return await self.users_edit(web, req, res)

        @app.post('/users/del', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def users_del(req:Request, res:Response):
            return await self.users_del(web, req, res)

        @app.post('/gui/apikey/add', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        @app.post('/users/apikey/add', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def users_apikey_add(req:Request, res:Response):
            return await self.users_apikey_add(web, req, res)

        @app.post('/gui/apikey/del', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        @app.post('/users/apikey/del', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def users_apikey_del(req:Request, res:Response):
            return await self.users_apikey_del(web, req, res)

        @app.get('/groups/list', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def groups_list(req:Request, res:Response):
            return await self.groups_list(web, req, res)

        @app.post('/groups/add', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def groups_add(req:Request, res:Response):
            return await self.groups_add(web, req, res)

        @app.post('/groups/edit', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def groups_edit(req:Request, res:Response):
            return await self.groups_edit(web, req, res)

        @app.post('/groups/del', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def groups_del(req:Request, res:Response):
            return await self.groups_del(web, req, res)

        @app.get('/roles/list', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def roles_list(req:Request, res:Response):
            return await self.roles_list(web, req, res)

        @app.get('/cmdrules/list', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def cmdrules_list(req:Request, res:Response):
            return await self.cmdrules_list(web, req, res)

        @app.get('/pathrules/list', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def pathrules_list(req:Request, res:Response):
            return await self.pathrules_list(web, req, res)

        @app.get('/passsetting/list', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def passsetting_list(req:Request, res:Response):
            return await self.passsetting_list(web, req, res)

        @app.post('/password/change', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def password_change(req:Request, res:Response):
            return await self.password_change(web, req, res)


    async def users_list(self, web:Web, req:Request, res:Response):
        """
        ユーザー一覧を取得します

        Args:
            web (Web): Webオブジェクト
            req (Request): リクエストオブジェクト
            res (Response): レスポンスオブジェクト
        Returns:
            dict: ユーザー一覧を含む辞書
        """
        signin = web.signin.check_signin(req, res)
        if signin is not None:
            return signin
        if web.signin.signin_file_data is None:
            return dict(error='signin_file_data is None.')
        web.options.audit_exec(req, res, web)
        user_list = web.user_list(None)
        st, msg, _ = self.totp_list.list_info(web.data, None, req, web)
        if st != self.totp_list.RESP_SUCCESS:
            return st, msg, None
        totp_list = msg.get('success', {}).get('data', [])
        for user in user_list:
            for totp in totp_list:
                if str(totp['uid']) == str(user['uid']):
                    user['totp_exists'] = totp['exists']
        return user_list

    async def users_add(self, web:Web, req:Request, res:Response):
        """
        ユーザーを追加します

        Args:
            web (Web): Webオブジェクト
            req (Request): リクエストオブジェクト
            res (Response): レスポンスオブジェクト
        Returns:
            dict: 操作結果を含む辞書
        """
        signin = web.signin.check_signin(req, res)
        if signin is not None:
            return signin
        if web.signin.signin_file_data is None:
            return dict(error='signin_file_data is None.')
        try:
            form = await req.json()
            web.user_add(form, req=req)
            form.update(dict(password='******', new_password='******', confirm_password='******',
                                apikey_name='first', valid_days=360, note='APIKey for initial registration.'))
            try:
                web.apikey_add(req, form)
            except FileExistsError as e:
                pass # 既にAPIKeyが存在する場合は無視する
            web.options.audit_exec(req, res, web, body=form)
            return dict(success='add user')
        except Exception as e:
            return dict(warn=str(e))

    async def users_edit(self, web:Web, req:Request, res:Response):
        """
        ユーザーを編集します

        Args:
            web (Web): Webオブジェクト
            req (Request): リクエストオブジェクト
            res (Response): レスポンスオブジェクト
        Returns:
            dict: 操作結果を含む辞書
        """
        signin = web.signin.check_signin(req, res)
        if signin is not None:
            return signin
        if web.signin.signin_file_data is None:
            return dict(error='signin_file_data is None.')
        try:
            form = await req.json()
            web.user_edit(form, req=req)
            form.update(dict(password='******', new_password='******', confirm_password='******'))
            web.options.audit_exec(req, res, web, body=form)
            return dict(success='edit user')
        except Exception as e:
            return dict(warn=str(e))

    async def users_del(self, web:Web, req:Request, res:Response):
        """
        ユーザーを削除します

        Args:
            web (Web): Webオブジェクト
            req (Request): リクエストオブジェクト
            res (Response): レスポンスオブジェクト
        Returns:
            dict: 操作結果を含む辞書
        """
        signin = web.signin.check_signin(req, res)
        if signin is not None:
            return signin
        if web.signin.signin_file_data is None:
            return dict(error='signin_file_data is None.')
        try:
            form = await req.json()
            if req.session['signin']['uid'] == form.get('uid', None):
                raise ValueError('You cannot delete yourself.')
            web.user_del(form.get('uid', None), req=req)
            form.update(dict(password='******', new_password='******', confirm_password='******'))
            web.options.audit_exec(req, res, web, body=form)
            return dict(success='delete user')
        except Exception as e:
            return dict(warn=str(e))

    async def users_apikey_add(self, web:Web, req:Request, res:Response):
        """
        APIキーを追加します

        Args:
            web (Web): Webオブジェクト
            req (Request): リクエストオブジェクト
            res (Response): レスポンスオブジェクト
        Returns:
            dict: 操作結果を含む辞書
        """
        signin = web.signin.check_signin(req, res)
        if signin is not None:
            return signin
        if web.signin.signin_file_data is None:
            return dict(error='signin_file_data is None.')
        try:
            form = await req.json()
            apikey = web.apikey_add(req, form)
            form.update(dict(password='******', new_password='******', confirm_password='******'))
            web.options.audit_exec(req, res, web, body=form)
            return dict(success=apikey)
        except Exception as e:
            return dict(warn=str(e))

    async def users_apikey_del(self, web:Web, req:Request, res:Response):
        """
        APIキーを削除します

        Args:
            web (Web): Webオブジェクト
            req (Request): リクエストオブジェクト
            res (Response): レスポンスオブジェクト
        Returns:
            dict: 操作結果を含む辞書
        """
        signin = web.signin.check_signin(req, res)
        if signin is not None:
            return signin
        if web.signin.signin_file_data is None:
            return dict(error='signin_file_data is None.')
        try:
            form = await req.json()
            web.apikey_del(req, form)
            form.update(dict(password='******', new_password='******', confirm_password='******'))
            web.options.audit_exec(req, res, web, body=form)
            return dict(success=f"ApiKey deleted successfully.")
        except Exception as e:
            return dict(warn=str(e))

    async def groups_list(self, web:Web, req:Request, res:Response):
        """
        グループ一覧を取得します

        Args:
            web (Web): Webオブジェクト
            req (Request): リクエストオブジェクト
            res (Response): レスポンスオブジェクト
        Returns:
            dict: グループ一覧を含む辞書
        """
        signin = web.signin.check_signin(req, res)
        if signin is not None:
            return signin
        if web.signin.signin_file_data is None:
            return dict(error='signin_file_data is None.')
        try:
            web.options.audit_exec(req, res, web)
            buildin_user = web.is_buildin_user(req.session.get('signin', {}).get('name', ''))
            buildin_group = web.is_buildin_group(req.session.get('signin', {}).get('groups', []))
            return web.group_list(None, ret_hidden=(buildin_user or buildin_group))
        except Exception as e:
            return dict(warn=str(e))

    async def groups_add(self, web:Web, req:Request, res:Response):
        """
        グループを追加します

        Args:
            web (Web): Webオブジェクト
            req (Request): リクエストオブジェクト
            res (Response): レスポンスオブジェクト
        Returns:
            dict: 操作結果を含む辞書
        """
        signin = web.signin.check_signin(req, res)
        if signin is not None:
            return signin
        if web.signin.signin_file_data is None:
            return dict(error='signin_file_data is None.')
        try:
            form = await req.json()
            buildin_user = web.is_buildin_user(req.session.get('signin', {}).get('name', ''))
            buildin_group = web.is_buildin_group(req.session.get('signin', {}).get('groups', []))
            web.group_add(form, my_buildin_user=buildin_user, my_buildin_group=buildin_group)
            web.options.audit_exec(req, res, web, body=form)
            return dict(success='add group')
        except Exception as e:
            return dict(warn=str(e))

    async def groups_edit(self, web:Web, req:Request, res:Response):
        """
        グループを編集します

        Args:
            web (Web): Webオブジェクト
            req (Request): リクエストオブジェクト
            res (Response): レスポンスオブジェクト
        Returns:
            dict: 操作結果を含む辞書
        """
        signin = web.signin.check_signin(req, res)
        if signin is not None:
            return signin
        if web.signin.signin_file_data is None:
            return dict(error='signin_file_data is None.')
        try:
            form = await req.json()
            buildin_user = web.is_buildin_user(req.session.get('signin', {}).get('name', ''))
            buildin_group = web.is_buildin_group(req.session.get('signin', {}).get('groups', []))
            web.group_edit(form, my_buildin_user=buildin_user, my_buildin_group=buildin_group)
            web.options.audit_exec(req, res, web, body=form)
            return dict(success='edit group')
        except Exception as e:
            return dict(warn=str(e))

    async def groups_del(self, web:Web, req:Request, res:Response):
        """
        グループを削除します

        Args:
            web (Web): Webオブジェクト
            req (Request): リクエストオブジェクト
            res (Response): レスポンスオブジェクト
        Returns:
            dict: 操作結果を含む辞書
        """
        signin = web.signin.check_signin(req, res)
        if signin is not None:
            return signin
        if web.signin.signin_file_data is None:
            return dict(error='signin_file_data is None.')
        try:
            form = await req.json()
            if form.get('gid', None) in req.session['signin']['gids']:
                raise ValueError('You cannot delete yourself group.')
            buildin_user = web.is_buildin_user(req.session.get('signin', {}).get('name', ''))
            buildin_group = web.is_buildin_group(req.session.get('signin', {}).get('groups', []))
            web.group_del(form.get('gid', None), my_buildin_user=buildin_user, my_buildin_group=buildin_group)
            web.options.audit_exec(req, res, web, body=form)
            return dict(success='delete group')
        except Exception as e:
            return dict(warn=str(e))

    async def roles_list(self, web:Web, req:Request, res:Response):
        """
        ロール一覧を取得します

        Args:
            web (Web): Webオブジェクト
            req (Request): リクエストオブジェクト
            res (Response): レスポンスオブジェクト
        Returns:
            dict: ロール一覧を含む辞書
        """
        signin = web.signin.check_signin(req, res)
        if signin is not None:
            return signin
        if web.signin.signin_file_data is None:
            return dict(error='signin_file_data is None.')
        try:
            web.options.audit_exec(req, res, web)
            return [r.name for r in web.list_role(req)]
        except Exception as e:
            return dict(warn=str(e))

    async def cmdrules_list(self, web:Web, req:Request, res:Response):
        """
        コマンドルール一覧を取得します

        Args:
            web (Web): Webオブジェクト
            req (Request): リクエストオブジェクト
            res (Response): レスポンスオブジェクト
        Returns:
            dict: コマンドルール一覧を含む辞書
        """
        signin = web.signin.check_signin(req, res)
        if signin is not None:
            return signin
        data = web.signin.signin_file_data
        if data is None:
            return dict(error='signin_file_data is None.')
        try:
            return data['cmdrule']
        except Exception as e:
            return dict(warn=str(e))

    async def pathrules_list(self, web:Web, req:Request, res:Response):
        """
        パスルール一覧を取得します

        Args:
            web (Web): Webオブジェクト
            req (Request): リクエストオブジェクト
            res (Response): レスポンスオブジェクト
        Returns:
            dict: パスルール一覧を含む辞書
        """
        signin = web.signin.check_signin(req, res)
        if signin is not None:
            return signin
        data = web.signin.signin_file_data
        if data is None:
            return dict(error='signin_file_data is None.')
        try:
            return data['pathrule']
        except Exception as e:
            return dict(warn=str(e))

    async def passsetting_list(self, web:Web, req:Request, res:Response):
        """
        パスワード設定一覧を取得します

        Args:
            web (Web): Webオブジェクト
            req (Request): リクエストオブジェクト
            res (Response): レスポンスオブジェクト
        Returns:
            dict: パスワード設定一覧を含む辞書
        """
        signin = web.signin.check_signin(req, res)
        if signin is not None:
            return signin
        data = web.signin.signin_file_data
        if data is None:
            return dict(error='signin_file_data is None.')
        try:
            return data['password']
        except Exception as e:
            return dict(warn=str(e))

    async def password_change(self, web:Web, req:Request, res:Response):
        """
        パスワードを変更します

        Args:
            web (Web): Webオブジェクト
            req (Request): リクエストオブジェクト
            res (Response): レスポンスオブジェクト
        Returns:
            dict: 操作結果を含む辞書
        """
        signin = web.signin.check_signin(req, res)
        if signin is not None:
            return signin
        if web.signin.signin_file_data is None:
            return dict(error='signin_file_data is None.')
        try:
            form = await req.json()
            ret = web.change_password(form.get('user_name', None), form.get('password', None),
                                form.get('new_password', None), form.get('confirm_password', None))
            form.update(dict(password='******', new_password='******', confirm_password='******'))
            web.options.audit_exec(req, res, web, body=form)
            return ret
        except Exception as e:
            return dict(warn=str(e))

    def toolmenu(self, web:Web) -> Dict[str, Any]:
        """
        ツールメニューの情報を返します

        Args:
            web (Web): Webオブジェクト
        
        Returns:
            Dict[str, Any]: ツールメニュー情報
        
        Sample::

            {
                'filer': {
                    'html': 'Filer',
                    'href': 'filer',
                    'target': '_blank',
                    'css_class': 'dropdown-item',
                    'onclick': 'alert("filer")'
                }
            }
        """
        return dict(users=dict(html='Users', href='users', target='_blank', css_class='dropdown-item'))
