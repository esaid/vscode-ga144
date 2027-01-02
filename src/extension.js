const vscode = require('vscode');
const path = require('path'); // module for working with file paths
const fs = require('fs');

function activate(context) {
    // Obtenir le chemin d'installation de l'extension
    const extensionPath = context.extensionPath;
    const python = process.platform === 'win32' ? 'python' : 'python3';
    // terminal running ga144_terminal.py (it keeps the serial port open)
    let terminalGa144;
    // vscode.window.showInformationMessage('Extension path: ' + extensionPath);
    //  vue dans Explorer ga144
    // send file to serial port
    let viewSend = vscode.window.registerTreeDataProvider('View.ga144-send', {
        getChildren() {
            return ['Send', 'Terminal', 'Stream', 'Flash', 'Flash file', 'Stream audio', 'Flash audio'];
        },
        getTreeItem(element) {
            let treeItem = {
                label: element,
                collapsibleState: vscode.TreeItemCollapsibleState.None,
            };

            if (element === 'Send') {
                treeItem.command = {

                    command: 'myExtension.Ga144_Send',
                    title: 'Send'
                };
            }
            else if (element === 'Terminal') {
                treeItem.command = {

                    command: 'myExtension.Ga144_Terminal',
                    title: 'Terminal'
                };
            }
            else if (element === 'Flash file') {
                treeItem.command = {

                    command: 'myExtension.Ga144_Flash_File',
                    title: 'Flash file'
                };
            }
            else if (element === 'Flash audio') {
                treeItem.command = {

                    command: 'myExtension.Ga144_Flash_Audio',
                    title: 'Flash audio'
                };
            }
            else if (element === 'Stream audio') {
                treeItem.command = {

                    command: 'myExtension.Ga144_Stream_Audio',
                    title: 'Stream audio'
                };
            }
            else if (element === 'Stream') {
                treeItem.command = {

                    command: 'myExtension.Ga144_Stream',
                    title: 'Stream'
                };
            }
            else if (element === 'Flash') {
                treeItem.command = {

                    command: 'myExtension.Ga144_Flash',
                    title: 'Flash'
                };
            }
            return treeItem;
        }
    });
    // compilation
    let viewCompile = vscode.window.registerTreeDataProvider('View.ga144-compile', {
        getChildren() {
            return ['Compilation'];
        },
        getTreeItem(element) {
            let treeItem = {
                label: element,
                collapsibleState: vscode.TreeItemCollapsibleState.None,
            };

            if (element === 'Compilation') {
                treeItem.command = {

                    command: 'myExtension.Ga144_Compile',
                    title: 'Compilation'
                };
            }
            return treeItem;
        }
    });

    // A serial port can be opened by one program only ("Access denied" on Windows
    // otherwise, administrator rights do not help). The port is held by the GA144
    // terminal and by the Send task (ga --port keeps listening until it is stopped).
    async function releaseSerialPort() {
        let released = false;
        if (terminalGa144) {
            terminalGa144.dispose();
            terminalGa144 = undefined;
            released = true;
        }
        for (const execution of vscode.tasks.taskExecutions) {
            if (execution.task.name === 'GA144 Send Programming' ||
                execution.task.name === 'GA144 Stream Audio') {
                execution.terminate();
                released = true;
            }
        }
        if (released) {
            // let the operating system close the port
            await new Promise(resolve => setTimeout(resolve, 1000));
        }
    }

    // configuration serial-port
    let viewConfiguration = vscode.window.registerTreeDataProvider('View.ga144-configuration', {
        getChildren() {
            return ['Configuration Serial Port', 'Read Serial port', 'Test GA144', 'Readme'];
        },
        getTreeItem(element) {
            let treeItem = {
                label: element,
                collapsibleState: vscode.TreeItemCollapsibleState.None,
            };

            if (element === 'Configuration Serial Port') {
                treeItem.command = {

                    command: 'myExtension.Ga144_Serial_Port',
                    title: 'Configuration Serial Port'
                };
            }
            else if (element === 'Read Serial port') {
                treeItem.command = {

                    command: 'myExtension.MyConfigurationSerialPort',
                    title: ''
                };
            }
            else if (element === 'Test GA144') {
                treeItem.command = {

                    command: 'myExtension.Ga144_Test',
                    title: 'Test GA144'
                };
            }
            else if (element === 'Readme') {
                treeItem.command = {

                    command: 'myExtension.Readme',
                    title: ''
                };
            }
            return treeItem;
        }

    });

    // commands for ga144
    let disposableHello = vscode.commands.registerCommand('myExtension.sayHello', function () {
        vscode.window.showInformationMessage('Hello World!');
    });

    let disposableConfigurationSerialPort = vscode.commands.registerCommand('myExtension.MyConfigurationSerialPort', function () {
        vscode.window.showInformationMessage(vscode.workspace.getConfiguration().get('myExtension.MyConfigurationSerialPort') + ' on Serial Port');
        setTimeout(() => {
        }, 1000)
    });

    let disposableReadme = vscode.commands.registerCommand('myExtension.Readme', function () {
        vscode.window.showInformationMessage('find in -->  Parameter : My configuration Serial Port');

    });

    let disposableCompile = vscode.commands.registerCommand('myExtension.Ga144_Compile', function () {
        // Vérifiez si un éditeur est actif
        const editor = vscode.window.activeTextEditor;
        if (!editor) {
            vscode.window.showErrorMessage("Aucun fichier actif.");
            return;
        }
        const srcPath = path.dirname(editor.document.fileName) + '/'; // -d ${srcPath}
        const librariesPath = path.join(extensionPath, '/Libraries/');
        // const fileName = (editor.document.fileName).replace(srcPath, '');
        const fileName = path.basename(editor.document.fileName);
        vscode.window.showInformationMessage('File name: ' + fileName);


        // le chemin absolu du script
        const scriptPrecompilationtPath = path.join(extensionPath, 'launch_script_gaparser2.py')
        const commandPrecompilation = `${scriptPrecompilationtPath} -dl ${librariesPath} -d ${srcPath} -f ${fileName} -e ${extensionPath}`;
        // le fichier avec  _.ga
        const dotIndex = fileName.lastIndexOf('.');
        const fileName_ga = path.join(srcPath, (fileName.slice(0, dotIndex) + '_' + fileName.slice(dotIndex)));
        const filename_assembleur = path.join(srcPath, (fileName.slice(0, dotIndex) + '_assembleur_.ga'));
        const scriptCompilationPath = path.join(extensionPath, 'launch_script_ga.py')
        const commandCompilation = `${scriptCompilationPath} -f ${fileName_ga} -e ${extensionPath}`;
        vscode.window.showInformationMessage('filename_ga : ' + fileName_ga);
        vscode.window.showInformationMessage('Pre-Compilation: ' + commandPrecompilation);
        const precompiler_task = new vscode.Task(
            { type: 'shell' },
            vscode.TaskScope.Workspace,
            'GA144 Pre-Compilation',
            'customTask',
            new vscode.ShellExecution(python, [scriptPrecompilationtPath, '-dl', librariesPath, '-d', srcPath, '-f', fileName, '-e', extensionPath]),

        );

        vscode.window.showInformationMessage('Compilation: ' + commandCompilation);
        const compiler_task = new vscode.Task(
            { type: 'shell' },
            vscode.TaskScope.Workspace,
            'GA144 Compilation',
            'customTask',
            new vscode.ShellExecution(python, [scriptCompilationPath, '-f', fileName_ga, '-e', extensionPath, '>', filename_assembleur]),
            // implementation sauveagarde fichier_assembleur a faire
        )

        // Événement pour détecter la fin de la tâche
        const disposable = vscode.tasks.onDidEndTaskProcess((event) => {

            if (event.execution.task.name === 'GA144 Pre-Compilation') {
                vscode.window.showInformationMessage('Starting Compilation Task...');
                vscode.tasks.executeTask(compiler_task);

                disposable.dispose(); // Nettoie l'écouteur après l'exécution
            }
        });

        vscode.tasks.executeTask(precompiler_task);

        vscode.window.showInformationMessage('Compilation All Done');
    });

    let disposableSend = vscode.commands.registerCommand('myExtension.Ga144_Send', async function () {
        // /ex : /dev/ttyUSB0  linux
        // ex : COM4   windows
        // Vérifiez si un éditeur est actif
        const extensionPath = context.extensionPath;
        const editor = vscode.window.activeTextEditor;
        const fileName = path.basename(editor.document.fileName);
        const srcPath = path.dirname(editor.document.fileName);
        const dotIndex = fileName.lastIndexOf('.');
        const fileName_ga_path = path.join(srcPath, (fileName.slice(0, dotIndex) + '_' + fileName.slice(dotIndex)));
        const port = vscode.workspace.getConfiguration().get('myExtension.MyConfigurationSerialPort');
        if (!(await ensurePortWritable(port))) {
            return;
        }
        // only one program can hold the serial port: stop the other owners first
        await releaseSerialPort();
        // le chemin absolu du script
        const scriptPath = path.join(extensionPath, 'launch_send_script.py');
        const link = serialLink();
        const send_task = new vscode.Task(
            { type: 'shell' },
            vscode.TaskScope.Workspace,
            'GA144 Send Programming',
            'customTask',
            new vscode.ShellExecution(python, [scriptPath, fileName_ga_path, '--port', port,
                '--speed', String(link.speed), '--timing', String(link.timing), extensionPath]),
        ); // script to execute from extensionPath and file example from current folder
        vscode.tasks.executeTask(send_task);
        vscode.window.showInformationMessage('Send  all Done');

    });

    // Boot the pre-compiled program (<name>_.ga) and open an interactive terminal on the
    // same serial port: keys typed go to the GA144 (node 708, see 708recv.ga), words
    // sent by the GA144 (708serial.ga) are printed. Boot and terminal must share one
    // open port, closing it resets the chip (RTS) and the program is lost.
    let disposableTerminal = vscode.commands.registerCommand('myExtension.Ga144_Terminal', async function () {
        const editor = vscode.window.activeTextEditor;
        if (!editor) {
            vscode.window.showErrorMessage('No active file.');
            return;
        }
        const fileName = path.basename(editor.document.fileName);
        const srcPath = path.dirname(editor.document.fileName);
        const dotIndex = fileName.lastIndexOf('.');
        const baseName = fileName.slice(0, dotIndex);
        const extName = fileName.slice(dotIndex);
        // accept either foo.ga (uses foo_.ga) or the pre-compiled foo_.ga itself
        const fileName_ga_path = baseName.endsWith('_')
            ? editor.document.fileName
            : path.join(srcPath, baseName + '_' + extName);
        if (!fs.existsSync(fileName_ga_path)) {
            vscode.window.showErrorMessage(fileName_ga_path + ' not found, run GA144 Compile first.');
            return;
        }
        const port = vscode.workspace.getConfiguration().get('myExtension.MyConfigurationSerialPort');
        if (!(await ensurePortWritable(port))) {
            return;
        }
        const scriptPath = path.join(extensionPath, 'ga144_terminal.py');
        const link = serialLink();
        const shellArgs = [scriptPath, port, fileName_ga_path, '--speed', String(link.speed), '--timing', String(link.timing)];
        // optional copy of the ga_tools package shipped with the extension
        // (otherwise ga_tools must be installed in the python used here)
        const gaToolsPath = path.join(extensionPath, 'ga144_script', 'ga_tools_src');
        if (fs.existsSync(path.join(gaToolsPath, 'ga_tools'))) {
            shellArgs.push('--ga-tools', gaToolsPath);
        }
        // only one owner of the serial port at a time
        await releaseSerialPort();
        terminalGa144 = vscode.window.createTerminal({
            name: 'GA144 Terminal',
            shellPath: python,
            shellArgs: shellArgs
        });
        terminalGa144.show();
    });

    // As in arrayForth, in two steps: "Stream" freezes the boot stream of a program
    // that works (<name>_.ga -> <name>_stream_.bin), "Flash" writes that file into
    // the SPI flash of the kit, it then starts at power-up / reset with J26 out.
    function flashFiles() {
        const editor = vscode.window.activeTextEditor;
        if (!editor) {
            vscode.window.showErrorMessage('No active file.');
            return undefined;
        }
        const fileName = path.basename(editor.document.fileName);
        const srcPath = path.dirname(editor.document.fileName);
        const dotIndex = fileName.lastIndexOf('.');
        const baseName = fileName.slice(0, dotIndex);
        const extName = fileName.slice(dotIndex);
        // accept either foo.ga or the pre-compiled foo_.ga
        const isCompiled = baseName.endsWith('_');
        const name = isCompiled ? baseName.slice(0, -1) : baseName;
        const compiled = path.join(srcPath, name + '_' + extName);
        // the source changed after the last compilation
        const outdated = !isCompiled && fs.existsSync(compiled) && (editor.document.isDirty ||
            fs.statSync(editor.document.fileName).mtimeMs > fs.statSync(compiled).mtimeMs);
        return { fileName, compiled, outdated, stream: path.join(srcPath, name + '_stream_.bin') };
    }

    // run ga144_flash.py as a task and report how it ended
    async function runFlashTool(taskName, args, success, failure) {
        const link = serialLink();
        const taskArgs = [path.join(extensionPath, 'ga144_flash.py'), ...args,
            '--speed', String(link.speed), '--timing', String(link.timing)];
        const gaToolsPath = path.join(extensionPath, 'ga144_script', 'ga_tools_src');
        if (fs.existsSync(path.join(gaToolsPath, 'ga_tools'))) {
            taskArgs.push('--ga-tools', gaToolsPath);
        }
        const task = new vscode.Task(
            { type: 'shell' },
            vscode.TaskScope.Workspace,
            taskName,
            'customTask',
            new vscode.ShellExecution(python, taskArgs),
        );
        const listener = vscode.tasks.onDidEndTaskProcess((event) => {
            if (event.execution.task.name !== taskName) {
                return;
            }
            listener.dispose();
            if (event.exitCode === 0) {
                vscode.window.showInformationMessage(success);
            } else {
                vscode.window.showErrorMessage(failure);
            }
        });
        await vscode.tasks.executeTask(task);
    }

    let disposableStream = vscode.commands.registerCommand('myExtension.Ga144_Stream', async function () {
        const files = flashFiles();
        if (!files) {
            return;
        }
        if (!fs.existsSync(files.compiled)) {
            vscode.window.showErrorMessage(files.compiled + ' not found, run GA144 Compile first.');
            return;
        }
        if (files.outdated) {
            vscode.window.showWarningMessage(files.fileName + ' changed after the last compilation, ' +
                'the stream is made from the older ' + path.basename(files.compiled) + '.');
        }
        await runFlashTool('GA144 Stream', ['stream', files.compiled, files.stream],
            'Stream saved: ' + path.basename(files.stream),
            'Stream generation failed, see the terminal.');
    });

    let disposableFlash = vscode.commands.registerCommand('myExtension.Ga144_Flash', async function () {
        const taskName = 'GA144 Flash Programming';
        if (vscode.tasks.taskExecutions.some(execution => execution.task.name === taskName)) {
            vscode.window.showWarningMessage('The flash is already being written.');
            return;
        }
        const files = flashFiles();
        if (!files) {
            return;
        }
        const hasStream = fs.existsSync(files.stream);
        const hasCompiled = fs.existsSync(files.compiled);
        if (!hasStream && !hasCompiled) {
            vscode.window.showErrorMessage(files.compiled + ' not found, run GA144 Compile first.');
            return;
        }
        // the program was compiled again after the stream was made
        const newer = hasStream && hasCompiled &&
            fs.statSync(files.compiled).mtimeMs > fs.statSync(files.stream).mtimeMs;
        const port = vscode.workspace.getConfiguration().get('myExtension.MyConfigurationSerialPort');
        if (!(await ensurePortWritable(port))) {
            return;
        }
        // writing replaces what the flash contains, and needs the jumper: ask first
        let detail = 'Put jumper J26 IN before writing. The start of the flash is erased ' +
            '(a program already stored there, such as eForth or polyForth, is lost).';
        const streamLabel = 'Flash the stream';
        const generateLabel = 'Generate stream and flash';
        const labels = [];
        if (hasStream) {
            labels.push(streamLabel);
            detail += '\n\nStream: ' + path.basename(files.stream) + ', made ' +
                fs.statSync(files.stream).mtime.toLocaleString() + '.';
        }
        if (!hasStream || newer) {
            labels.push(generateLabel);
            detail += hasStream
                ? '\n\n' + path.basename(files.compiled) + ' is newer than this stream.'
                : '\n\nNo stream yet for this program.';
        }
        if (files.outdated) {
            detail += '\n\nWarning: ' + files.fileName + ' changed after the last compilation.';
        }
        const choice = await vscode.window.showWarningMessage(
            'Write the SPI flash (' + port + ')?', { modal: true, detail: detail }, ...labels);
        if (!choice) {
            return;
        }
        await releaseSerialPort();
        await runFlashTool(taskName,
            [port, 'write', choice === streamLabel ? files.stream : files.compiled],
            'Flash written and verified. Put jumper J26 OUT, then press reset.',
            'Flash writing failed, see the terminal. Is J26 IN and the port free?');
    });

    // Write a stream chosen in a file dialog (<name>_stream_.bin, or a flash backup)
    let disposableFlashFile = vscode.commands.registerCommand('myExtension.Ga144_Flash_File', async function () {
        const taskName = 'GA144 Flash Programming';
        if (vscode.tasks.taskExecutions.some(execution => execution.task.name === taskName)) {
            vscode.window.showWarningMessage('The flash is already being written.');
            return;
        }
        const editor = vscode.window.activeTextEditor;
        const folder = vscode.workspace.workspaceFolders && vscode.workspace.workspaceFolders[0];
        const startUri = editor
            ? vscode.Uri.file(path.dirname(editor.document.fileName))
            : folder && folder.uri;
        const picked = await vscode.window.showOpenDialog({
            canSelectMany: false,
            defaultUri: startUri,
            filters: { 'GA144 flash stream': ['bin'] },
            openLabel: 'Flash this file',
            title: 'Choose a stream to write into the SPI flash'
        });
        if (!picked) {
            return;
        }
        const file = picked[0].fsPath;
        const port = vscode.workspace.getConfiguration().get('myExtension.MyConfigurationSerialPort');
        if (!(await ensurePortWritable(port))) {
            return;
        }
        const writeLabel = 'Write flash';
        const stats = fs.statSync(file);
        const choice = await vscode.window.showWarningMessage(
            'Write ' + path.basename(file) + ' into the SPI flash (' + port + ')?',
            {
                modal: true,
                detail: 'Put jumper J26 IN before writing. The start of the flash is erased ' +
                    '(a program already stored there, such as eForth or polyForth, is lost).\n\n' +
                    stats.size + ' bytes, made ' + stats.mtime.toLocaleString() + '.'
            }, writeLabel);
        if (choice !== writeLabel) {
            return;
        }
        await releaseSerialPort();
        await runFlashTool(taskName, [port, 'write', file],
            'Flash written and verified. Put jumper J26 OUT, then press reset.',
            'Flash writing failed, see the terminal. Is J26 IN and the port free?');
    });

    // Play an audio file of the PC on the PCM5102A DAC (source_python/stream.py)
    let disposableStreamAudio = vscode.commands.registerCommand('myExtension.Ga144_Stream_Audio', async function () {
        if (vscode.tasks.taskExecutions.some(execution => execution.task.name === 'GA144 Flash Programming')) {
            vscode.window.showWarningMessage('The flash is being written, stream afterwards.');
            return;
        }
        const files = await vscode.window.showOpenDialog({
            canSelectMany: false,
            openLabel: 'Play',
            filters: { 'Audio': ['mp3', 'wav', 'flac', 'ogg', 'm4a', 'aac', 'opus'], 'All files': ['*'] }
        });
        if (!files) {
            return;
        }
        const mode = await vscode.window.showQuickPick([
            { label: 'Stereo', description: '921600 baud', args: ['--stereo'] },
            { label: 'Mono', description: '460800 baud', args: [] }
        ], { placeHolder: 'PCM5102A wired, jumper J26 IN' });
        if (!mode) {
            return;
        }
        const port = vscode.workspace.getConfiguration().get('myExtension.MyConfigurationSerialPort');
        if (!(await ensurePortWritable(port))) {
            return;
        }
        await releaseSerialPort();
        const task = new vscode.Task(
            { type: 'process' },
            vscode.TaskScope.Workspace,
            'GA144 Stream Audio',
            'customTask',
            // no shell: the file name needs no quoting
            new vscode.ProcessExecution(python,
                [path.join(extensionPath, 'source_python', 'stream.py'), port, files[0].fsPath, ...mode.args]));
        await vscode.tasks.executeTask(task);
    });

    // Write an audio file and its player in the SPI flash (source_python/flashplay.py):
    // the kit then plays it alone
    let disposableFlashAudio = vscode.commands.registerCommand('myExtension.Ga144_Flash_Audio', async function () {
        const taskName = 'GA144 Flash Programming';
        if (vscode.tasks.taskExecutions.some(execution => execution.task.name === taskName)) {
            vscode.window.showWarningMessage('The flash is already being written.');
            return;
        }
        const files = await vscode.window.showOpenDialog({
            canSelectMany: false,
            openLabel: 'Write to flash',
            filters: { 'Audio': ['mp3', 'wav', 'flac', 'ogg', 'm4a', 'aac', 'opus'], 'All files': ['*'] }
        });
        if (!files) {
            return;
        }
        const mode = await vscode.window.showQuickPick([
            { label: 'Stereo', description: 'up to 5 min 30 on a 16 MB flash', args: [] },
            { label: 'Mono', description: 'up to 11 min on a 16 MB flash', args: ['--mono'] }
        ], { placeHolder: 'PCM5102A wired, jumper J26 IN' });
        if (!mode) {
            return;
        }
        const port = vscode.workspace.getConfiguration().get('myExtension.MyConfigurationSerialPort');
        if (!(await ensurePortWritable(port))) {
            return;
        }
        const writeLabel = 'Write flash';
        const choice = await vscode.window.showWarningMessage(
            'Write ' + path.basename(files[0].fsPath) + ' into the SPI flash (' + port + ')?',
            {
                modal: true,
                detail: 'Put jumper J26 IN before writing. The player is written at address 0 and the ' +
                    'sound at 1 MB: what was stored there is lost.'
            }, writeLabel);
        if (choice !== writeLabel) {
            return;
        }
        await releaseSerialPort();
        const task = new vscode.Task(
            { type: 'process' },
            vscode.TaskScope.Workspace,
            taskName,
            'customTask',
            // no shell: the file name needs no quoting
            new vscode.ProcessExecution(python,
                [path.join(extensionPath, 'source_python', 'flashplay.py'), port, files[0].fsPath, ...mode.args]));
        const ended = vscode.tasks.onDidEndTaskProcess(event => {
            if (event.execution.task.name !== taskName) {
                return;
            }
            ended.dispose();
            if (event.exitCode === 0) {
                vscode.window.showInformationMessage('Sound written. Put jumper J26 OUT, then press reset.');
            } else {
                vscode.window.showErrorMessage('Writing failed, see the terminal. Is J26 IN and the port free?');
            }
        });
        await vscode.tasks.executeTask(task);
    });

    // Open the serial port and read a few words from the GA144 (ga144_test.py)
    const testOutput = vscode.window.createOutputChannel('GA144 Test');
    let testRunning = false;
    let disposableTest = vscode.commands.registerCommand('myExtension.Ga144_Test', async function () {
        if (testRunning) {
            return;
        }
        if (vscode.tasks.taskExecutions.some(execution => execution.task.name === 'GA144 Flash Programming')) {
            vscode.window.showWarningMessage('The flash is being written, test again afterwards.');
            return;
        }
        const port = vscode.workspace.getConfiguration().get('myExtension.MyConfigurationSerialPort');
        if (!(await ensurePortWritable(port))) {
            return;
        }
        testRunning = true;
        try {
            const speed = await pickSpeed();
            if (speed === undefined) {
                return;
            }
            const testArgs = [path.join(extensionPath, 'ga144_test.py'), port];
            if (speed !== 'auto') {
                testArgs.push(String(speed));
            }
            await releaseSerialPort();
            testOutput.clear();
            testOutput.show(true);
            const code = await new Promise(resolve => {
                let last = '';
                const child = require('child_process').spawn(python,
                    testArgs,
                    { env: { ...process.env, PYTHONIOENCODING: 'utf-8' } });
                const show = data => {
                    last += data.toString();
                    testOutput.append(data.toString());
                };
                child.stdout.setEncoding('utf8');
                child.stderr.setEncoding('utf8');
                child.stdout.on('data', show);
                child.stderr.on('data', show);
                const timer = setTimeout(() => child.kill(), 120000);
                child.on('error', err => {
                    clearTimeout(timer);
                    resolve({ ok: false, message: 'Cannot run ' + python + ': ' + err.message });
                });
                child.on('close', status => {
                    clearTimeout(timer);
                    const lines = last.trim().split(/\r?\n/);
                    resolve({ ok: status === 0, message: lines[lines.length - 1] || 'Test interrupted.' });
                });
            });
            if (code.ok) {
                vscode.window.showInformationMessage(code.message);
                await keepLink(code.message);
            } else {
                vscode.window.showErrorMessage(code.message);
            }
        } finally {
            testRunning = false;
        }
    });

    let disposableCloseTerminal = vscode.window.onDidCloseTerminal(closed => {
        if (closed === terminalGa144) {
            terminalGa144 = undefined;
        }
    });

    let disposableSerialPort = vscode.commands.registerCommand('myExtension.Ga144_Serial_Port', function () {
        const panel = vscode.window.createWebviewPanel(
            'myWebview', // Identifiant interne de la Webview
            'Configuration Serial Port', // Titre de la Webview
            vscode.ViewColumn.One, // Panneau dans lequel la Webview s'affiche
            {
                enableScripts: true // Autorise JavaScript dans la Webview
            });

        panel.webview.html = getWebviewSerialPortContent();
        // Écoute des messages de la Webview
        panel.webview.onDidReceiveMessage(
            message => {
                switch (message.command) {
                    case 'portInput':
                        saveSetting('myExtension.MyConfigurationSerialPort', message.port, 'Serial Port');
                        break;
                }
            },
            undefined,
            context.subscriptions
        );
    });

    context.subscriptions.push(disposableHello, disposableConfigurationSerialPort, disposableSerialPort, disposableReadme, viewConfiguration, viewCompile, viewSend, disposableCompile, disposableSend, disposableTerminal, disposableCloseTerminal, disposableStream, disposableFlash, disposableFlashFile, disposableStreamAudio, disposableFlashAudio, disposableTest, testOutput);

}

// Speed of the serial link (set by Test GA144), and chip timing (%) for programs with a fixed bit time.
const SPEEDS = [921600, 460800, 230400, 115200];
function serialLink() {
    const config = vscode.workspace.getConfiguration();
    const speed = Number(config.get('myExtension.TerminalSpeed'));
    const timing = Number(config.get('myExtension.ChipTiming'));
    return {
        speed: SPEEDS.includes(speed) ? speed : 460800,
        timing: Number.isInteger(timing) && Math.abs(timing) < 50 ? timing : 0
    };
}

// Menu of Test GA144. Returns 'auto', a speed, or undefined when it is closed.
async function pickSpeed() {
    const current = serialLink().speed;
    const items = [{
        label: 'Automatic', description: 'the highest speed that works, from 921600 down', value: 'auto'
    }].concat(SPEEDS.map(speed => ({
        label: speed + ' baud', description: speed === current ? 'current' : '', value: speed
    })));
    const picked = await vscode.window.showQuickPick(items, {
        title: 'Test GA144', placeHolder: 'Speed of the serial link'
    });
    return picked && picked.value;
}

// Keep the speed checked by Test GA144 (last line of ga144_test.py). The chip timing
// is measured by the chip itself at boot; myExtension.ChipTiming only remains for
// programs with their own 708serial.ga.
async function keepLink(message) {
    const found = / at (\d+) baud/.exec(message);
    if (found && Number(found[1]) !== serialLink().speed) {
        await saveSetting('myExtension.TerminalSpeed', Number(found[1]), 'Terminal speed');
    }
}

// Save a user setting, and confirm it only once it is in effect.
async function saveSetting(key, value, name) {
    try {
        await vscode.workspace.getConfiguration().update(key, value, vscode.ConfigurationTarget.Global);
    } catch (err) {
        // e.g. VS Code refuses to write in a settings.json with a syntax error
        const openLabel = 'Open settings.json';
        const choice = await vscode.window.showErrorMessage(
            name + ' ' + value + ' not saved: ' + err.message, openLabel);
        if (choice === openLabel) {
            vscode.commands.executeCommand('workbench.action.openSettingsJson');
        }
        return;
    }
    // a value in the workspace settings has priority over the user settings
    const current = vscode.workspace.getConfiguration().get(key);
    if (current !== value) {
        vscode.window.showWarningMessage(name + ' ' + value + ' saved in the user settings, but the workspace settings (.vscode/settings.json) still impose ' + current + '.');
        return;
    }
    vscode.window.showInformationMessage(name + ' : ' + value);
}

// On Linux/macOS the serial device (e.g. /dev/ttyUSB0) needs read/write access for the
// user. Returns true when it is usable. Otherwise offers a fix, run through sudo in a
// terminal (the user types the password there), and returns false: retry afterwards.
// On Windows a COM port has no file permissions ("access denied" there means that
// another program, e.g. ga --port or a terminal, already holds the port).
async function ensurePortWritable(port) {
    if (process.platform === 'win32') {
        return true;
    }
    try {
        fs.accessSync(port, fs.constants.R_OK | fs.constants.W_OK);
        return true;
    } catch (err) {
        if (err.code === 'ENOENT') {
            vscode.window.showErrorMessage('Serial port ' + port + ' not found. Is the GA144 kit connected?');
            return false;
        }
        const chmodLabel = 'Fix now (sudo chmod a+rw)';
        const groupLabel = 'Add me to the dialout group';
        const choice = await vscode.window.showWarningMessage(
            'No read/write access to ' + port + '.', chmodLabel, groupLabel);
        // the port comes from the user settings: refuse anything that is not a plain path
        if (choice && /^[\w\/.\-]+$/.test(port)) {
            const term = vscode.window.createTerminal('GA144 serial permissions');
            term.show();
            if (choice === chmodLabel) {
                // until the device is unplugged
                term.sendText('sudo chmod a+rw ' + port);
            } else {
                // permanent, log out and in again afterwards
                term.sendText('sudo usermod -aG dialout "$USER"');
            }
        }
        return false;
    }
}

function getWebviewSerialPortContent() {
    return `
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>UI de l'Extension</title>
            <style>
                body {
                    font-family: Arial, sans-serif;
                    padding: 20px;
                }
                input {
                    padding: 8px;
                    margin-right: 10px;
                    border: 1px solid #ccc;
                    border-radius: 4px;
                }
                button {
                    padding: 8px 20px;
                    background-color: #007acc;
                    color: white;
                    border: none;
                    border-radius: 4px;
                    cursor: pointer;
                }
            </style>
        </head>
        <body>
            <h1>Configuration Serial Port</h1>
            <input type="text" id="portInput" placeholder="Input serial port" />
            <button onclick="sendPort()">Send</button>
            <script>
                // Pour la communication avec l'extension VSCode
                const vscode = acquireVsCodeApi();

                function sendPort() {
                    const portValue = document.getElementById('portInput').value.trim();            
                    
                    if (portValue) {
                        vscode.postMessage({
                            command: 'portInput',
                            port: portValue
                        });                        
                    } else {                        
                        alert('Veuillez entrer un port série.');
                    }
                }
            </script>
        </body>
        </html>
    `;
}


function deactivate() { }

module.exports = {
    activate,
    deactivate
};
