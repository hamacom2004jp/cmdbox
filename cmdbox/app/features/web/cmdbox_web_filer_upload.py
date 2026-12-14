from cmdbox.app import feature
from cmdbox.app import common
from cmdbox.app.features.web import cmdbox_web_exec_cmd
from cmdbox.app.web import Web
from fastapi import FastAPI, Query, Request, Response, HTTPException
from fastapi.responses import PlainTextResponse
from pathlib import Path
from starlette.datastructures import UploadFile
import shutil


class FilerUpload(cmdbox_web_exec_cmd.ExecCmd):
    def route(self, web:Web, app:FastAPI) -> None:
        """
        webモードのルーティングを設定します

        Args:
            web (Web): Webオブジェクト
            app (FastAPI): FastAPIオブジェクト
        """
        @app.post('/filer/upload', response_class=PlainTextResponse, responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def filer_upload(req:Request, res:Response,
                               svpath:str=Query(..., description="サーバー上のパス"),):
            signin = web.signin.check_signin(req, res)
            if signin is not None:
                raise HTTPException(status_code=401, detail=self.DEFAULT_401_MESSAGE)
            return await self.filer_upload(web, req, res)

    async def filer_upload(self, web:Web, req:Request, res:Response) -> str:
        """
        ファイルをアップロードする

        Args:
            web (Web): Webオブジェクト
            req (Request): リクエスト
            res (Response): レスポンス
        
        Returns:
            str: 結果
        """
        q = dict(**req.query_params)
        svpath = q.get('svpath')
        if svpath is None:
            raise HTTPException(status_code=400, detail="Missing 'svpath' query parameter.")
        web.logger.info(f"filer_upload: svpath={svpath}")
        opt = dict(mode='client', cmd='file_upload',
                   host=web.redis_host, port=web.redis_port, password=web.redis_password, svname=web.svname,
                   retry_count=web.retry_count, retry_interval=web.retry_interval, timeout=web.timeout,
                   scope=q.get("scope"), client_data=q.get('client_data'), overwrite=('overwrite' in q))
        form = await req.form()
        upload_root = (Path(web.data) / '.uploads_tmp' / common.gen_uuid()).resolve()
        upload_root.mkdir(parents=True, exist_ok=True)
        try:
            for _, fv in form.multi_items():
                if not isinstance(fv, UploadFile): continue
                # アップロードファイルのファイルパスを正規化する
                filename = (fv.filename or '').replace('\\', '/').strip()
                while '//' in filename:
                    filename = filename.replace('//', '/')
                filename = filename.lstrip('/')
                if filename == '':
                    raise HTTPException(status_code=400, detail="Invalid upload filename.")
                path_parts = []
                for part in filename.split('/'):
                    if part in ['', '.']:
                        continue
                    if part == '..' or ':' in part:
                        raise HTTPException(status_code=400, detail=f"Unsafe upload filename: {filename}")
                    path_parts.append(part)
                if len(path_parts) == 0:
                    raise HTTPException(status_code=400, detail="Invalid upload filename.")
                rel_upload_path = Path(*path_parts)
                upload_file:Path = (upload_root / rel_upload_path).resolve()
                try:
                    upload_file.relative_to(upload_root)
                except ValueError:
                    raise HTTPException(status_code=400, detail=f"Unsafe upload filename: {fv.filename}")
                # アップロード先のディレクトリが存在しない場合は作成する
                if not upload_file.parent.exists():
                    upload_file.parent.mkdir(parents=True, exist_ok=True)
                opt['svpath'] = str(Path(svpath) / rel_upload_path.parent).replace('\\','/')
                opt['upload_file'] = str(upload_file.relative_to(Path(web.data).absolute())).replace('\\','/')
                if not web.signin.check_cmd(req, res, opt['mode'], opt['cmd'], opt):
                    return str(dict(warn=f'Execute command denyed. mode={opt["mode"]}, cmd={opt["cmd"]}, title=file_upload'))
                with upload_file.open('wb') as wfp:
                    shutil.copyfileobj(fv.file, wfp)
                web.options.audit_exec(req, res, web,
                                       body=dict(scope=opt.get('scope'), svpath=svpath, upload_file=opt.get('upload_file')))
                ret = await self.exec_cmd(req, res, web, "file_upload", opt, nothread=True)
                if type(ret) is dict and 'success' not in ret:
                    return str(ret)
                if type(ret) is list and (len(ret) == 0 or 'success' not in ret[0]):
                    return str(ret)
        finally:
            shutil.rmtree(upload_root, ignore_errors=True)
        return 'upload success'
        #return f'upload {upload.filename}'
