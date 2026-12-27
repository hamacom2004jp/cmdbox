from cmdbox.app import feature
from cmdbox.app.web import Web
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.responses import HTMLResponse
from typing import Dict, Any
import logging


class License(feature.WebFeature):
    def route(self, web: Web, app: FastAPI) -> None:
        """
        webモードのライセンス画面ルーティングを設定します

        Args:
            web (Web): Webオブジェクト
            app (FastAPI): FastAPIオブジェクト
        """
        ondemand_load = web.logger.level == logging.DEBUG
        self.license_html = web.doc_root / 'assets' / 'license' / 'license.html'
        if not ondemand_load:
            if not self.license_html.is_file():
                raise FileNotFoundError(f'license_html is not found. ({self.license_html})')
            with open(self.license_html, 'r', encoding='utf-8') as f:
                self.license_html_data = f.read()

        @app.get('/license', response_class=HTMLResponse, responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        @app.post('/license', response_class=HTMLResponse, responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def license(req: Request, res: Response):
            signin = web.signin.check_signin(req, res)
            if signin is not None:
                return signin
            em, headers = self.etag(web, req, str(self.license_html.stat().st_mtime_ns))
            if em:
                return Response(status_code=304, headers=headers)
            if ondemand_load:
                if not self.license_html.is_file():
                    raise HTTPException(status_code=404, detail=f'license_html is not found. ({self.license_html})')
                with open(self.license_html, 'r', encoding='utf-8') as f:
                    web.options.audit_exec(req, res, web)
                    return HTMLResponse(f.read(), headers=headers)
            web.options.audit_exec(req, res, web)
            return HTMLResponse(self.license_html_data, headers=headers)

    def toolmenu(self, web: Web) -> Dict[str, Any]:
        return dict(license=dict(html='License', href='license', target='_blank', css_class='dropdown-item'))
