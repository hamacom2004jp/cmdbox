.. -*- coding: utf-8 -*-

****************************************************
Command Reference ( Common )
****************************************************

This is a common option that can be specified for all commands.


Common Options
===============

.. csv-table::
    :widths: 20, 10, 70
    :header-rows: 1

    "Option","Required","Description"
    "-m, --mode","","Specify the startup mode."
    "-c, --cmd","","Specify the command."
    "-h","","help display"
    "-v, --version","","Display version"
    "-u,--useopt <Option File to save>","Required if `-s` is specified.","Specify the file where the options are saved."
    "-s,--saveopt","","Save the specified options to the file specified by `-u`."
    "-d,--debug","","Starts in debug mode."
    "-f,--format","","Output the processing result in an easy-to-read format. If not specified, output in json format."
    "-t,--tag <tag>","","Specify the tag for this command."
    "--host <host>","str","","required","localhost","","Specify the service host of the Redis server."
    "--port <port>","int","","required","6379","","Specify the service port of the Redis server."
    "--password <password>","passwd","","required","password","","Specify the access password of the Redis server (optional). If omitted, `password` is used."
    "--svname <svname>","str","","required","cmdbox","","Specify the service name of the inference server. If omitted, `server` is used."
    "--retry_count <retry_count>","int","","","3","","Specifies the number of reconnections to the Redis server.If less than 0 is specified, reconnection is forever."
    "--retry_interval <retry_interval>","int","","","5","","Specifies the number of seconds before reconnecting to the Redis server."
    "--timeout <timeout>","int","","","60","","Specify the maximum waiting time until the server responds."
    "--client_data <dir>","dir","","","","","Specify the path to the client-side data folder."
    "--clmsg_id <id>","","Specifies the message ID of the client. If omitted, uuid4 will be generated."
    "--language <language>","","Specify the language at the time of command execution."
    "--description <description>","","Specifies a description of this command registration, used to help the Agent understand the use of this command."
    "--debug_attach","","Specify whether to enable attaching to the debug process."
    "--debug_attach_port","","Specify the port number to attach to the debug process."
    "--logsv","","Enables logsv. Logsv is a feature that synchronizes log file writing among multiple processes. If there is already an active process with logsv enabled, it will be ignored."
    "--output_raw","","If the operation is successful, the result is output to standard output in base64-decoded form. If multiple results are returned, only the first one is output."
    "-o, --output_json <Destination file for processing result json>","","Unavailable: Specify the destination file for saving the processing result json."
    "-a, --output_json_append","","Unavailable: Save the processing result json file by appending."
    "--output_no_validate","","Disable validation of the processing result."
    "--capture_stdout","","Unavailable: Available only in GUI mode. Captures standard output during command execution and displays it on the execution result screen."
    "--capture_maxsize <size>","","Unavailable: Available only in GUI mode. Specifies the maximum capture size of standard output when executing commands."
    "--cache_clear","","Specify if the cache should be cleared."
    "--cache_timeout <sec>","","Specify the cache timeout in seconds."
    "--save_mode <mode>","","Specify the save mode. `add` adds a new option, and `update` updates an existing option. If omitted, the command performs its default action."
    "--signin_user <user>","","Specify the signed-in user."
    "--signin_groups <groups>","","Specify the groups to which the signed-in user belongs."
    "--allow_groups <groups>","","Specify the groups that are allowed to run the command-let."
    "--tenant_id <tenant_id>","","Specify the tenant ID."
