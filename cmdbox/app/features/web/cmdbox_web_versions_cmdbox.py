from cmdbox import version
from cmdbox.app import common, feature
from cmdbox.app.license import license
from cmdbox.app.web import Web
from fastapi import FastAPI, Request, Response, HTTPException
from pathlib import Path
import cmdbox


class VersionsCmdbox(feature.WebFeature):
    def route(self, web:Web, app:FastAPI) -> None:
        """
        webモードのルーティングを設定します

        Args:
            web (Web): Webオブジェクト
            app (FastAPI): FastAPIオブジェクト
        """
        @app.get('/versions', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def versions(req:Request, res:Response):
            hash_value = int(common.hash_password(self.ver.__version__, 'md5')[:16], 16)
            em, headers = self.etag(web, req, str(hash_value), force_cache=True)
            if em:
                return Response(status_code=304, headers=headers)
            res.headers.update(headers)
            ret = dict()
            if hasattr(self.ver, '__version__'): ret['version'] = self.ver.__version__
            if hasattr(self.ver, '__appid__'): ret['appid'] = self.ver.__appid__
            if hasattr(self.ver, '__title__'): ret['title'] = self.ver.__title__
            if hasattr(self.ver, '__copyright__'): ret['copyright'] = self.ver.__copyright__
            if hasattr(self.ver, '__logo__'): ret['logo'] = self.ver.__logo__
            if hasattr(self.ver, '__description__'): ret['description'] = self.ver.__description__.split('\n')
            if hasattr(self.ver, '__pypiurl__'): ret['pyurl'] = self.ver.__pypiurl__
            if hasattr(self.ver, '__srcurl__'): ret['srcurl'] = self.ver.__srcurl__
            if hasattr(self.ver, '__docurl__'): ret['docurl'] = self.ver.__docurl__
            return ret

        @app.get('/versions_cmdbox', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def versions_cmdbox(req:Request, res:Response):
            signin = web.signin.check_signin(req, res)
            if signin is not None:
                raise HTTPException(status_code=401, detail=self.DEFAULT_401_MESSAGE)
            logo = [version.__logo__]
            return logo + version.__description__.split('\n')

        @app.get('/versions_used', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def versions_used(req:Request, res:Response):
            signin = web.signin.check_signin(req, res)
            if signin is not None:
                raise HTTPException(status_code=401, detail=self.DEFAULT_401_MESSAGE)
            ret = []
            files_txt = Path(self.ver.__file__).parent / 'licenses' / 'files.txt'
            if not files_txt.is_file():
                files_txt = Path(version.__file__).parent / 'licenses' / 'files.txt'
            with open(files_txt, 'r', encoding='utf-8') as f:
                for i, line in enumerate(f.readlines()):
                    parts = line.strip().split('\t')
                    ret.append(parts)
            voicevox_license_list = Path(self.ver.__file__).parent / 'web' / 'voicevox_license_list.txt'
            if not voicevox_license_list.is_file():
                voicevox_license_list = Path(version.__file__).parent / 'web' / 'voicevox_license_list.txt'
            with open(voicevox_license_list, 'r', encoding='utf-8') as f:
                for i, line in enumerate(f.readlines()):
                    parts = line.strip().split('\t')
                    ret.append(parts)
            assets_license_list = Path(self.ver.__file__).parent / 'web' / 'assets_license_list.txt'
            if not assets_license_list.is_file():
                assets_license_list = Path(version.__file__).parent / 'web' / 'assets_license_list.txt'
            with open(assets_license_list, 'r', encoding='utf-8') as f:
                for i, line in enumerate(f.readlines()):
                    parts = line.strip().split('\t')
                    ret.append(parts)
            return ret

        @app.get('/this_license', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        @app.post('/this_license', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def this_license(req:Request, res:Response):
            lic = license.License.getInstance()
            if req.method == 'POST':
                lic.cache.clear()
            license_info = lic.load_license().get('payload', {}) or {}
            exclude = ['appcls', 'ver', 'encrypt_pass', 'machine_info', 'machine_hashes']
            ret = ['The licenses installed with this software are as follows.',
                   f"{license_info.get('appcls', self.ver.__title__) or self.ver.__title__} " + \
                   f"{license_info.get('ver', self.ver.__version__) or self.ver.__version__}"]
            ret += [f'{k}: {v}' for k, v in license_info.items() if k not in exclude]
            return ret
