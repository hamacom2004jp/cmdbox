from cmdbox.app import feature
from cmdbox.app.web import Web
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.responses import HTMLResponse
from typing import Dict, Any
import logging


class Status(feature.WebFeature):
    def route(self, web: Web, app: FastAPI) -> None:
        """
        webモードのルーティングを設定します

        Args:
            web (Web): Webオブジェクト
            app (FastAPI): FastAPIオブジェクト
        """
        ondemand_load = web.logger.level == logging.DEBUG
        self.status_html = web.doc_root / 'assets' / 'status' / 'status.html'
        if not ondemand_load:
            if self.status_html is not None:
                if not self.status_html.is_file():
                    raise FileNotFoundError(f'status_html is not found. ({self.status_html})')
                with open(self.status_html, 'r', encoding='utf-8') as f:
                    self.status_html_data = f.read()

        @app.get('/status', response_class=HTMLResponse, responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        @app.post('/status', response_class=HTMLResponse, responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def status(req: Request, res: Response):
            signin = web.signin.check_signin(req, res)
            if signin is not None:
                return signin
            em, headers = self.etag(web, req, str(self.status_html.stat().st_mtime_ns))
            if em:
                return Response(status_code=304, headers=headers)
            if ondemand_load:
                if not self.status_html.is_file():
                    raise HTTPException(status_code=404, detail=f'status_html is not found. ({self.status_html})')
                with open(self.status_html, 'r', encoding='utf-8') as f:
                    web.options.audit_exec(req, res, web)
                    return HTMLResponse(f.read(), headers=headers)
            else:
                web.options.audit_exec(req, res, web)
                return HTMLResponse(self.status_html_data, headers=headers)

    def toolmenu(self, web: Web) -> Dict[str, Any]:
        """
        ツールメニューの情報を返します

        Args:
            web (Web): Webオブジェクト

        Returns:
            Dict[str, Any]: ツールメニュー情報
        """
        return dict(status=dict(html='Status', href='status', target='_blank', css_class='dropdown-item'))
