.. -*- coding: utf-8 -*-

*********************************
Command Reference ( notice mode )
*********************************

List of notice mode commands.

notice ( del ) : ``cmdbox -m notice -c del <Option>``
=====================================================

- Delete notice information.

.. csv-table::
    :widths: 20, 8, 8, 8, 12, 18, 26
    :header-rows: 1

    "Option","Type","Multi","Required","Default","Choices","Description"
    "--notice_id <notice_id>","str","","required","","","Specify notice ID to delete."

**Output Schema**

This command implements ``output_schema()`` returning ``Result`` model.

.. code-block:: json

    {
      "success": {
        "save_mode": "string",
        "performance": [
          {
            "key": "string",
            "value": null
          }
        ],
        "notice_id": "string",
        "msg": "string"
      },
      "warn": {},
      "error": {},
      "output_schema": {},
      "end": false
    }

.. csv-table::
    :widths: 25, 10, 10, 15, 40
    :header-rows: 1

    "Field","Type","Required","Default","Description"
    "success","Data | null","no","null","成功した場合の結果"
    "success.save_mode","str | null","no","null","保存モード"
    "success.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "success.notice_id","str | null","no","null","削除されたお知らせID"
    "success.msg","str | null","no","null","処理結果のメッセージ"
    "warn","dict[str, any] | list[any] | Data | str | bool | null","no","null","警告がある場合の結果"
    "warn.save_mode","str | null","no","null","保存モード"
    "warn.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "error","dict[str, any] | list[any] | Data | str | bool | null","no","null","エラーがある場合の結果"
    "error.save_mode","str | null","no","null","保存モード"
    "error.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "output_schema","dict[str, any] | null","no","null","スキーマ情報"
    "end","bool | null","no","null","終了フラグ"


notice ( list ) : ``cmdbox -m notice -c list <Option>``
=======================================================

- Lists registered notices.

.. csv-table::
    :widths: 20, 8, 8, 8, 12, 18, 26
    :header-rows: 1

    "Option","Type","Multi","Required","Default","Choices","Description"
    "--kwd <kwd>","str","","","","","Specify notice_id to search for. Uses partial matching."

**Output Schema**

This command implements ``output_schema()`` returning ``Result`` model.

.. code-block:: json

    {
      "success": {
        "save_mode": "string",
        "performance": [
          {
            "key": "string",
            "value": null
          }
        ],
        "data": [
          {
            "notice_id": "string",
            "notice_title": "string",
            "notice_type": "string",
            "notice_short": "string",
            "notice_content": "string",
            "notice_attachments": [
              "string"
            ],
            "notice_from": "string",
            "display_start": "string",
            "display_end": "string",
            "display_log": "string",
            "display_type": "string",
            "target_groups": [
              "string"
            ],
            "target_users": [
              "string"
            ],
            "source_groups": [
              "string"
            ],
            "saved_at": "string"
          }
        ],
        "msg": "string"
      },
      "warn": {},
      "error": {},
      "output_schema": {},
      "end": false
    }

.. csv-table::
    :widths: 25, 10, 10, 15, 40
    :header-rows: 1

    "Field","Type","Required","Default","Description"
    "success","Data | null","no","null","成功した場合の結果"
    "success.save_mode","str | null","no","null","保存モード"
    "success.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "success.data","list[NoticeInfo] | null","no","null","お知らせ情報のリスト"
    "success.msg","str | null","no","null","処理結果のメッセージ"
    "warn","dict[str, any] | list[any] | Data | str | bool | null","no","null","警告がある場合の結果"
    "warn.save_mode","str | null","no","null","保存モード"
    "warn.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "error","dict[str, any] | list[any] | Data | str | bool | null","no","null","エラーがある場合の結果"
    "error.save_mode","str | null","no","null","保存モード"
    "error.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "output_schema","dict[str, any] | null","no","null","スキーマ情報"
    "end","bool | null","no","null","終了フラグ"


notice ( load ) : ``cmdbox -m notice -c load <Option>``
=======================================================

- Load a notice.
- Retrieves information for the specified notice_id.

.. csv-table::
    :widths: 20, 8, 8, 8, 12, 18, 26
    :header-rows: 1

    "Option","Type","Multi","Required","Default","Choices","Description"
    "--notice_id <notice_id>","str","","required","","","Specify notice_id to load."

**Output Schema**

This command implements ``output_schema()`` returning ``Result`` model.

.. code-block:: json

    {
      "success": {
        "save_mode": "string",
        "performance": [
          {
            "key": "string",
            "value": null
          }
        ],
        "data": {
          "notice_id": "string",
          "notice_title": "string",
          "notice_type": "string",
          "notice_short": "string",
          "notice_content": "string",
          "notice_attachments": [
            "string"
          ],
          "notice_from": "string",
          "display_start": "string",
          "display_end": "string",
          "display_log": "string",
          "display_type": "string",
          "target_groups": [
            "string"
          ],
          "target_users": [
            "string"
          ],
          "source_groups": [
            "string"
          ],
          "saved_at": "string"
        }
      },
      "warn": {},
      "error": {},
      "output_schema": {},
      "end": false
    }

.. csv-table::
    :widths: 25, 10, 10, 15, 40
    :header-rows: 1

    "Field","Type","Required","Default","Description"
    "success","Data | null","no","null","成功した場合の結果"
    "success.save_mode","str | null","no","null","保存モード"
    "success.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "success.data","NoticeData | null","no","null","お知らせ情報"
    "success.data.notice_id","str | null","no","null","お知らせID"
    "success.data.notice_title","str | null","no","null","お知らせタイトル"
    "success.data.notice_type","str | null","no","null","お知らせタイプ"
    "success.data.notice_short","str | null","no","null","お知らせ要約"
    "success.data.notice_content","str | null","no","null","お知らせ本文"
    "success.data.notice_attachments","list[str] | null","no","null","添付ファイル"
    "success.data.notice_from","str | null","no","null","発信者"
    "success.data.display_start","str | null","no","null","表示開始日時"
    "success.data.display_end","str | null","no","null","表示終了日時"
    "success.data.display_log","str | null","no","null","表示ログ記録方式"
    "success.data.display_type","str | null","no","null","表示タイプ"
    "success.data.target_groups","list[str] | null","no","null","対象グループ"
    "success.data.target_users","list[str] | null","no","null","対象ユーザー"
    "success.data.source_groups","list[str] | null","no","null","編集可能グループ"
    "success.data.saved_at","str | null","no","null","保存日時"
    "warn","dict[str, any] | list[any] | Data | str | bool | null","no","null","警告がある場合の結果"
    "warn.save_mode","str | null","no","null","保存モード"
    "warn.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "error","dict[str, any] | list[any] | Data | str | bool | null","no","null","エラーがある場合の結果"
    "error.save_mode","str | null","no","null","保存モード"
    "error.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "output_schema","dict[str, any] | null","no","null","スキーマ情報"
    "end","bool | null","no","null","終了フラグ"


notice ( log_add ) : ``cmdbox -m notice -c log_add <Option>``
=============================================================

- Add a notice view record.

.. csv-table::
    :widths: 20, 8, 8, 8, 12, 18, 26
    :header-rows: 1

    "Option","Type","Multi","Required","Default","Choices","Description"
    "--notice_id <notice_id>","str","","required","","","Specify notice_id to add a view record for."
    "--user_id <user_id>","str","","required","","","Specify user_id who viewed the notice."
    "--group_name <group_name>","str","","","","","Specify group name of the viewing user."
    "--action <action>","str","","required","view","view | confirm","Specify view action."
    "--displayed_at <displayed_at>","datetime","","","","","Specify displayed datetime. Current time is used if omitted."

**Output Schema**

This command implements ``output_schema()`` returning ``Result`` model.

.. code-block:: json

    {
      "success": {
        "save_mode": "string",
        "performance": [
          {
            "key": "string",
            "value": null
          }
        ],
        "data": {
          "notice_id": "string",
          "log_id": "string",
          "user_id": "string",
          "group_name": "string",
          "action": "string",
          "displayed_at": "string",
          "saved_at": "string"
        },
        "msg": "string"
      },
      "warn": {},
      "error": {},
      "output_schema": {},
      "end": false
    }

.. csv-table::
    :widths: 25, 10, 10, 15, 40
    :header-rows: 1

    "Field","Type","Required","Default","Description"
    "success","Data | null","no","null","成功した場合の結果"
    "success.save_mode","str | null","no","null","保存モード"
    "success.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "success.data","NoticeLogData | null","no","null","お知らせ参照記録"
    "success.data.notice_id","str | null","no","null","お知らせID"
    "success.data.log_id","str | null","no","null","ログID"
    "success.data.user_id","str | null","no","null","ユーザーID"
    "success.data.group_name","str | null","no","null","グループ名"
    "success.data.action","str | null","no","null","参照アクション"
    "success.data.displayed_at","str | null","no","null","表示日時"
    "success.data.saved_at","str | null","no","null","保存日時"
    "success.msg","str | null","no","null","処理結果メッセージ"
    "warn","dict[str, any] | list[any] | Data | str | bool | null","no","null","警告がある場合の結果"
    "warn.save_mode","str | null","no","null","保存モード"
    "warn.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "error","dict[str, any] | list[any] | Data | str | bool | null","no","null","エラーがある場合の結果"
    "error.save_mode","str | null","no","null","保存モード"
    "error.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "output_schema","dict[str, any] | null","no","null","スキーマ情報"
    "end","bool | null","no","null","終了フラグ"


notice ( log_del ) : ``cmdbox -m notice -c log_del <Option>``
=============================================================

- Delete a notice view record.

.. csv-table::
    :widths: 20, 8, 8, 8, 12, 18, 26
    :header-rows: 1

    "Option","Type","Multi","Required","Default","Choices","Description"
    "--notice_id <notice_id>","str","","required","","","Specify notice_id for log deletion."
    "--log_id <log_id>","str","","required","","","Specify log_id to delete."

**Output Schema**

This command implements ``output_schema()`` returning ``Result`` model.

.. code-block:: json

    {
      "success": {
        "save_mode": "string",
        "performance": [
          {
            "key": "string",
            "value": null
          }
        ],
        "notice_id": "string",
        "log_id": "string",
        "msg": "string"
      },
      "warn": {},
      "error": {},
      "output_schema": {},
      "end": false
    }

.. csv-table::
    :widths: 25, 10, 10, 15, 40
    :header-rows: 1

    "Field","Type","Required","Default","Description"
    "success","Data | null","no","null","成功した場合の結果"
    "success.save_mode","str | null","no","null","保存モード"
    "success.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "success.notice_id","str | null","no","null","お知らせID"
    "success.log_id","str | null","no","null","削除されたログID"
    "success.msg","str | null","no","null","処理結果のメッセージ"
    "warn","dict[str, any] | list[any] | Data | str | bool | null","no","null","警告がある場合の結果"
    "warn.save_mode","str | null","no","null","保存モード"
    "warn.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "error","dict[str, any] | list[any] | Data | str | bool | null","no","null","エラーがある場合の結果"
    "error.save_mode","str | null","no","null","保存モード"
    "error.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "output_schema","dict[str, any] | null","no","null","スキーマ情報"
    "end","bool | null","no","null","終了フラグ"


notice ( log_list ) : ``cmdbox -m notice -c log_list <Option>``
===============================================================

- Lists notice view records.

.. csv-table::
    :widths: 20, 8, 8, 8, 12, 18, 26
    :header-rows: 1

    "Option","Type","Multi","Required","Default","Choices","Description"
    "--notice_id <notice_id>","str","","required","","","Specify notice_id whose logs should be listed."
    "--kwd <kwd>","str","","","","","Specify log_id keyword for partial matching."

**Output Schema**

This command implements ``output_schema()`` returning ``Result`` model.

.. code-block:: json

    {
      "success": {
        "save_mode": "string",
        "performance": [
          {
            "key": "string",
            "value": null
          }
        ],
        "data": [
          {
            "notice_id": "string",
            "log_id": "string",
            "user_id": "string",
            "group_name": "string",
            "action": "string",
            "displayed_at": "string",
            "saved_at": "string"
          }
        ],
        "msg": "string"
      },
      "warn": {},
      "error": {},
      "output_schema": {},
      "end": false
    }

.. csv-table::
    :widths: 25, 10, 10, 15, 40
    :header-rows: 1

    "Field","Type","Required","Default","Description"
    "success","Data | null","no","null","成功した場合の結果"
    "success.save_mode","str | null","no","null","保存モード"
    "success.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "success.data","list[NoticeLogInfo] | null","no","null","お知らせ参照記録のリスト"
    "success.msg","str | null","no","null","処理結果のメッセージ"
    "warn","dict[str, any] | list[any] | Data | str | bool | null","no","null","警告がある場合の結果"
    "warn.save_mode","str | null","no","null","保存モード"
    "warn.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "error","dict[str, any] | list[any] | Data | str | bool | null","no","null","エラーがある場合の結果"
    "error.save_mode","str | null","no","null","保存モード"
    "error.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "output_schema","dict[str, any] | null","no","null","スキーマ情報"
    "end","bool | null","no","null","終了フラグ"


notice ( save ) : ``cmdbox -m notice -c save <Option>``
=======================================================

- Add or save notice information.

.. csv-table::
    :widths: 20, 8, 8, 8, 12, 18, 26
    :header-rows: 1

    "Option","Type","Multi","Required","Default","Choices","Description"
    "--notice_title <notice_title>","str","","required","","","Specify the notice title."
    "--notice_type <notice_type>","str","","required","infomation","news | topic | maintenance | infomation | message","Specify the notice type. news: News, topic: Topic, maintenance: Maintenance, infomation: Information, message: Message"
    "--display_type <display_type>","str","","required","card","card | toast | modal","Specify the display type of the notice. card: Card display, toast: Toast display, modal: Modal display"
    "--display_log <display_log>","str","","required","no","no | view | confirm","Specify when to record display logs. no: Do not record, view: Record on view, confirm: Record on confirm"
    "--notice_content <notice_content>","text","","required","","","Specify the notice body in Markdown format."
    "--notice_short <notice_short>","text","","","","","Specify the short summary of the notice. If omitted, it will be generated from the body."
    "--display_start <display_start>","datetime","","","","","Specify the display start datetime of the notice. If omitted, it will be displayed immediately."
    "--display_end <display_end>","datetime","","","","","Specify the display end datetime of the notice. If omitted, it will be displayed indefinitely."
    "--notice_from <notice_from>","str","","","","","Specify the sender of the notice."
    "--notice_attachments <notice_attachments>","file","multi","","","","Specify attachment file paths for the notice."
    "--target_groups <target_groups>","mlist","","","","","Specify target groups for this notice."
    "--target_users <target_users>","str","multi","","","","Specify target users for this notice."
    "--source_groups <source_groups>","mlist","","","","","Specify source groups that can edit this notice."
    "--notice_id <notice_id>","str","","","","","Specify notice ID. If omitted, it will be generated automatically."

**Output Schema**

This command implements ``output_schema()`` returning ``Result`` model.

.. code-block:: json

    {
      "success": {
        "save_mode": "string",
        "performance": [
          {
            "key": "string",
            "value": null
          }
        ],
        "data": {
          "notice_id": "string",
          "notice_title": "string",
          "notice_type": "string",
          "notice_short": "string",
          "notice_content": "string",
          "notice_attachments": [
            "string"
          ],
          "notice_from": "string",
          "display_start": "string",
          "display_end": "string",
          "display_log": "string",
          "display_type": "string",
          "target_groups": [
            "string"
          ],
          "target_users": [
            "string"
          ],
          "source_groups": [
            "string"
          ],
          "saved_at": "string"
        },
        "msg": "string"
      },
      "warn": {},
      "error": {},
      "output_schema": {},
      "end": false
    }

.. csv-table::
    :widths: 25, 10, 10, 15, 40
    :header-rows: 1

    "Field","Type","Required","Default","Description"
    "success","Data | null","no","null","成功した場合の結果"
    "success.save_mode","str | null","no","null","保存モード"
    "success.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "success.data","NoticeData | null","no","null","お知らせ情報"
    "success.data.notice_id","str | null","no","null","お知らせID"
    "success.data.notice_title","str | null","no","null","お知らせタイトル"
    "success.data.notice_type","str | null","no","null","お知らせタイプ"
    "success.data.notice_short","str | null","no","null","お知らせ要約"
    "success.data.notice_content","str | null","no","null","お知らせ本文"
    "success.data.notice_attachments","list[str] | null","no","null","添付ファイル"
    "success.data.notice_from","str | null","no","null","発信者"
    "success.data.display_start","str | null","no","null","表示開始日時"
    "success.data.display_end","str | null","no","null","表示終了日時"
    "success.data.display_log","str | null","no","null","表示ログ記録方式"
    "success.data.display_type","str | null","no","null","表示タイプ"
    "success.data.target_groups","list[str] | null","no","null","対象グループ"
    "success.data.target_users","list[str] | null","no","null","対象ユーザー"
    "success.data.source_groups","list[str] | null","no","null","編集可能グループ"
    "success.data.saved_at","str | null","no","null","保存日時"
    "success.msg","str | null","no","null","処理結果メッセージ"
    "warn","dict[str, any] | list[any] | Data | str | bool | null","no","null","警告がある場合の結果"
    "warn.save_mode","str | null","no","null","保存モード"
    "warn.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "error","dict[str, any] | list[any] | Data | str | bool | null","no","null","エラーがある場合の結果"
    "error.save_mode","str | null","no","null","保存モード"
    "error.performance","list[KeyVal] | null","no","null","パフォーマンス情報のリスト"
    "output_schema","dict[str, any] | null","no","null","スキーマ情報"
    "end","bool | null","no","null","終了フラグ"

