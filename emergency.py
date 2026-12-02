#!/usr/bin/env python3
"""Emergency AI — command-line entry point.

Usage:
  python emergency.py start              # start engines and web interface (default)
  python emergency.py chat               # terminal chat
  python emergency.py ask "question"     # single question in the terminal
  python emergency.py search "terms"     # search the guides
  python emergency.py prepare            # download the model, engines and Kiwix libraries (requires internet)
  python emergency.py status             # show installed and running components

Common options:
--lang en|pt|es
--local-only (turn off local-network sharing)
--port 8090
"""

import os
import sys
import time
import argparse
import threading

if __name__ == '__main__' and not globals().get('_UPGRADE_BOOTSTRAP'):
    from upgrade_recovery import launch
    sys.exit(launch(sys.argv[1:]))

if sys.version_info < (3, 8):
    sys.exit("Python 3.8+ is required.")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Ensure UTF-8 output in older Windows terminals.
for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from app import __version__  # noqa: E402
from app.config import launcher_command, LANGS, load_settings, platform_key  # noqa: E402

BANNER = r"""
  +-------------------------------------------------------------+
  |                         EMERGENCY AI                        |
  | Offline knowledge and assistance when the internet is down. |
  +-------------------------------------------------------------+
"""

MSG = {
    "pt": {"open": "Neste computador:", "lan": "Outro aparelho na mesma rede:", "stop": "Pressione Ctrl+C para encerrar.",
           "bye": "Encerrando…", "you": "Você", "ai": "IA", "exit": "(digite 'sair' para encerrar)", "src": "Fontes",
           "mode_llm": "modelo", "mode_search": "busca (sem IA generativa)", "mode_fallback": "orientação alternativa baseada em fontes", "starting": "Iniciando…"},
    "en": {"open": "This computer:", "lan": "Another device on the same network:", "stop": "Press Ctrl+C to stop.",
           "bye": "Shutting down…", "you": "You", "ai": "AI", "exit": "(type 'exit' to quit)", "src": "Sources",
           "mode_llm": "model", "mode_search": "search (no generative AI)", "mode_fallback": "source-backed fallback", "starting": "Starting…"},
    "es": {"open": "En este equipo:", "lan": "Otro dispositivo en la misma red:", "stop": "Pulsa Ctrl+C para salir.",
           "bye": "Cerrando…", "you": "Tú", "ai": "IA", "exit": "(escribe 'salir' para terminar)", "src": "Fuentes",
           "mode_llm": "modelo", "mode_search": "búsqueda (sin IA generativa)", "mode_fallback": "orientación alternativa basada en fuentes", "starting": "Iniciando…"},
}


STARTUP_MSG = {
    'en': {
        'qr': 'Scan with a phone on the same network:',
        'keep_open': 'Keep this window open while using Emergency AI.',
        'ready': 'Emergency AI is ready.',
        'interface': 'Emergency AI is open with limited features.',
        'ai_off': 'AI is turned off.',
        'ai_loading': 'AI is still loading. Built-in guides are available while you wait.',
        'ai_missing': 'AI is unavailable. You can still browse and search the available guides and libraries.',
        'model': 'AI model: {name}',
        'libraries_off': 'Offline libraries are turned off.',
        'libraries_missing': 'Offline libraries are unavailable.',
        'guides': 'Built-in guides remain available.',
        'opening': 'Opening your browser…',
        'manual': 'If it does not open, use the address above.',
        'browser_failed': 'Could not open your browser automatically. Open this address manually:',
        'log': 'Startup details:',
        'no_log': 'Startup details could not be saved.',
    },
    'pt': {
        'qr': 'Leia com um celular na mesma rede:',
        'keep_open': 'Mantenha esta janela aberta enquanto usa o Emergency AI.',
        'ready': 'Emergency AI está pronto.',
        'interface': 'Emergency AI está aberto com recursos limitados.',
        'ai_off': 'A IA está desativada.',
        'ai_loading': 'A IA ainda está carregando. Os guias locais estão disponíveis enquanto você espera.',
        'ai_missing': 'A IA está indisponível. Você ainda pode consultar e pesquisar os guias e bibliotecas disponíveis.',
        'model': 'Modelo de IA: {name}',
        'libraries_off': 'As bibliotecas offline estão desativadas.',
        'libraries_missing': 'As bibliotecas offline estão indisponíveis.',
        'guides': 'Os guias incluídos continuam disponíveis.',
        'opening': 'Abrindo seu navegador…',
        'manual': 'Se ele não abrir, use o endereço acima.',
        'browser_failed': 'Não foi possível abrir o navegador automaticamente. Abra este endereço manualmente:',
        'log': 'Detalhes da inicialização:',
        'no_log': 'Não foi possível salvar os detalhes da inicialização.',
    },
    'es': {
        'qr': 'Escanea con un teléfono en la misma red:',
        'keep_open': 'Mantén esta ventana abierta mientras usas Emergency AI.',
        'ready': 'Emergency AI está listo.',
        'interface': 'Emergency AI está abierto con funciones limitadas.',
        'ai_off': 'La IA está desactivada.',
        'ai_loading': 'La IA todavía está cargando. Las guías locales están disponibles mientras esperas.',
        'ai_missing': 'La IA no está disponible. Puedes consultar y buscar en las guías y bibliotecas disponibles.',
        'model': 'Modelo de IA: {name}',
        'libraries_off': 'Las bibliotecas sin conexión están desactivadas.',
        'libraries_missing': 'Las bibliotecas sin conexión no están disponibles.',
        'guides': 'Las guías incluidas siguen disponibles.',
        'opening': 'Abriendo tu navegador…',
        'manual': 'Si no se abre, usa la dirección de arriba.',
        'browser_failed': 'No se pudo abrir el navegador automáticamente. Abre esta dirección manualmente:',
        'log': 'Detalles del inicio:',
        'no_log': 'No se pudieron guardar los detalles del inicio.',
    },
}


def startup_summary(engine, launcher, settings, lang):
    from app.models import model_catalog_names

    m = STARTUP_MSG[lang]
    messages = []
    model = None
    if settings.get('llm_backend') == 'none':
        messages.append(m['ai_off'])
    else:
        llm = engine.llm()
        if llm:
            model = launcher.llm_model
            if not model and callable(getattr(llm, 'describe', None)):
                model = llm.describe().get('model')
        else:
            loading = launcher.llm_process is not None and launcher.llm_process.poll() is None
            messages.append(m['ai_loading' if loading else 'ai_missing'])
    if not settings.get('kiwix_enabled', True):
        messages.append(m['libraries_off'])
    elif not engine.kiwix_ok():
        messages.append(m['libraries_missing'])
    summary = [m['interface']] + messages + [m['guides']] if messages else [m['ready']]
    if model:
        summary.insert(1, m['model'].format(name=model_catalog_names().get(model, model)))
    return summary


def launch_browser(url, output, lang):
    m = STARTUP_MSG[lang]
    output.say('  ' + m['opening'])
    output.say('  ' + m['manual'])

    def launch():
        if not output.open_browser(url):
            output.say('  ' + m['browser_failed'] + ' ' + url)

    thread = threading.Thread(target=launch, name='browser-launch', daemon=True)
    thread.start()
    return thread


def lan_ip():
    import socket
    import ipaddress

    def usable(ip):
        addr = ipaddress.ip_address(ip)
        return not (addr.is_loopback or addr.is_unspecified or addr.is_multicast or addr.is_link_local)

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            # UDP connect selects a route; it does not send a packet or require internet.
            sock.connect(("192.0.2.1", 1))
            ip = sock.getsockname()[0]
            if usable(ip):
                return ip
    except OSError:
        pass
    try:
        for result in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = result[4][0]
            if usable(ip):
                return ip
    except OSError:
        pass
    return None


def print_connection_info(host, port, lang, stream=None):
    import ipaddress
    from app.qr import terminal_colors, terminal_qr

    stream = stream or sys.stdout
    m = MSG[lang]
    browser_host = '127.0.0.1' if host in ('0.0.0.0', 'localhost') else host
    print(f"\n  {m['open']}  http://{browser_host}:{port}/?lang={lang}", file=stream)
    ip = lan_ip() if host == '0.0.0.0' else host
    try:
        addr = ipaddress.ip_address(ip) if ip else None
    except ValueError:
        addr = None
    if addr and not (addr.is_loopback or addr.is_unspecified or addr.is_link_local):
        url = f'http://{ip}:{port}/?lang={lang}'
        print(f"  {m['lan']}  {url}", file=stream)
        qr = terminal_qr(url, color=terminal_colors(stream))
        try:
            qr.encode(getattr(stream, 'encoding', None) or 'utf-8')
        except UnicodeEncodeError:
            return  # The clickable URL still works in consoles without block characters.
        print('\n  ' + STARTUP_MSG[lang]['qr'], file=stream)
        print(qr, file=stream)


def cmd_start(args, settings):
    from app.engine import Engine
    from app.models import ModelManager
    from app.launcher import Launcher, port_in_use
    from app.net import open_url
    from app.server import serve
    from app.startup import ensure_ready
    from app.startup_output import StartupOutput
    from app.config import LOG_DIR

    host = args.host or settings.get("web_host", "0.0.0.0")
    port = args.port if args.port is not None else settings.get("web_port", 8090)
    browser_host = "127.0.0.1" if host in ("0.0.0.0", "localhost") else host
    url = f"http://{browser_host}:{port}/?lang={args.lang}"
    if port and port_in_use(int(port), browser_host):
        try:
            with open_url(url, timeout=2) as response:
                ours = response.headers.get("Server", "").startswith("Emergency-AI/")
                running_host = response.headers.get('X-Emergency-AI-Bind', '127.0.0.1')
        except Exception:
            ours = False
        if not ours:
            print(f"Port {port} is occupied by another service. Use 'start --port <number>'.")
            return 1
        if running_host != ('127.0.0.1' if host == 'localhost' else host):
            print("The running server uses a different network binding. Stop it with Ctrl+C in its console,")
            print("then restart with the requested sharing option (or choose a different --port).")
            return 1
        print(f"UI already running: {url}")
        print_connection_info(running_host, port, args.lang)
        if settings.get("open_browser", True) and not args.no_browser:
            output = StartupOutput(LOG_DIR)
            launch_browser(url, output, args.lang).join()
            print(f"  {STARTUP_MSG[args.lang]['log']} {output.path}" if output.path else STARTUP_MSG[args.lang]['no_log'])
        return 0

    m = MSG[args.lang]
    output = StartupOutput(LOG_DIR)
    output.say(BANNER)
    output.say(f"  v{__version__} — {platform_key()}\n")
    output.say(m["starting"])
    output.detail("Engine diagnostics: " + os.path.join(LOG_DIR, "llm.log"))
    output.detail("Library diagnostics: " + os.path.join(LOG_DIR, "kiwix.log"))
    report = ensure_ready(settings, args.lang) if not args.no_engines else {}
    launcher = Launcher(settings, say=output.say)
    if not args.no_engines:
        if not report.get("external_llm") and settings.get("llm_backend", "auto") in ("auto", "llamacpp", "openai"):
            launcher.start_llm()
        if not report.get("external_kiwix"):
            launcher.start_kiwix()
    engine = Engine(settings)
    models = ModelManager(engine, launcher, enabled=not args.no_engines and not report.get("external_llm"))
    try:
        httpd = serve(engine, settings, host, port, models=models)
    except OSError as e:
        print(f"Unable to open the app on {host}:{port}: {e}")
        launcher.stop()
        return 1
    port = httpd.server_address[1]
    url = f"http://{browser_host}:{port}/?lang={args.lang}"
    try:
        for message in startup_summary(engine, launcher, settings, args.lang):
            output.say('  ' + message)
        print_connection_info(httpd.server_address[0], port, args.lang)
        output.detail('Application URL: ' + url)
        if settings.get("open_browser", True) and not args.no_browser:
            launch_browser(url, output, args.lang)
        output.say('  ' + STARTUP_MSG[args.lang]['keep_open'])
        output.say(f"  {m['stop']}\n")
        output.say(f"  {STARTUP_MSG[args.lang]['log']} {output.path}" if output.path
                   else STARTUP_MSG[args.lang]['no_log'])
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n" + m["bye"])
    finally:
        httpd.server_close()
        models.close()
        launcher.stop()


def _print_answer(engine, question, lang, history):
    m = MSG[lang]
    sys.stdout.write(f"\n{m['ai']}: ")
    sys.stdout.flush()
    text, sources, info, retrieval = [], [], {}, {}
    for kind, data in engine.answer(question, lang, history=history):
        if kind == "sources":
            sources = data
        elif kind == "retrieval":
            retrieval = data
            from app.retrieval_cli import conflict_notice
            notice = conflict_notice(data, lang)
            if notice:
                print('\n' + notice, flush=True)
        elif kind == "token":
            text.append(data)
            sys.stdout.write(data)
            sys.stdout.flush()
        elif kind == "done":
            info = data
            retrieval = info.get('retrieval', retrieval)
    if sources:
        from app.retrieval_cli import state_label
        for omitted in (False, True):
            group = [s for s in sources if bool(s.get('context_omitted')) == omitted]
            if not group:
                continue
            suffix = {'en':' — not used', 'pt':' — não usadas', 'es':' — no usadas'}[lang] if omitted else ''
            print(f"\n\n{m['src']}{suffix}:")
            for s in group:
                where = s.get("link") or s.get("url") or f"knowledge/{s['lang']}/{s['doc_id']}.md#{s['anchor']}"
                reason = state_label(s.get('context_omitted_reason', 'context_budget'), lang) if omitted else ''
                snapshot = (' · ' + {'en':'Snapshot','pt':'Arquivo','es':'Archivo'}[lang] + ': ' + s['issued'][:10]) if s.get('issued') else ''
                print(f"  [{s['n']}] {s['doc_title']} › {s['section']}{snapshot}  ({where}) {reason}")
    if retrieval:
        from app.retrieval_cli import summary_text
        print(summary_text(retrieval, sources, lang))
    mode = m.get("mode_" + str(info.get("mode")), m["mode_search"])
    print(f"  — {mode}, {info.get('seconds', 0)}s\n")
    return "".join(text)


def _engine_with_launcher(args, settings):
    from app.engine import Engine
    from app.launcher import Launcher
    from app.startup import load_selection, _select_model
    try:
        _select_model(settings, load_selection())
    except ValueError:
        pass  # Available guides remain usable with damaged setup metadata.
    launcher = Launcher(settings, say=lambda *_: None)
    if not args.no_engines:
        backend = settings.get("llm_backend", "auto")
        from app.llm import detect_llm
        started = (backend in ("auto", "llamacpp", "openai")
                   and detect_llm(settings) is None and launcher.start_llm())
        launcher.start_kiwix()
        engine = Engine(settings)
        if started and launcher.procs:
            for _ in range(90):  # wait for the model to load
                if engine.llm(force=True):
                    break
                time.sleep(1)
    else:
        engine = Engine(settings)
    return engine, launcher


def cmd_chat(args, settings):
    m = MSG[args.lang]
    engine, launcher = _engine_with_launcher(args, settings)
    print(BANNER)
    print(m["exit"])
    history = []
    try:
        while True:
            try:
                q = input(f"\n{m['you']}: ").strip()
            except EOFError:
                break
            if q.lower() in ("sair", "exit", "quit", "salir"):
                break
            if not q:
                continue
            ans = _print_answer(engine, q, args.lang, history)
            history += [{"role": "user", "content": q}, {"role": "assistant", "content": ans}]
            history = history[-8:]
    except KeyboardInterrupt:
        pass
    finally:
        launcher.stop()


def cmd_ask(args, settings):
    engine, launcher = _engine_with_launcher(args, settings)
    try:
        _print_answer(engine, " ".join(args.text), args.lang, [])
    finally:
        launcher.stop()


def cmd_search(args, settings):
    from app.knowledge import KnowledgeBase
    kb = KnowledgeBase()
    for score, ch in kb.search(" ".join(args.text), args.lang, k=args.k):
        print(f"[{score:5.2f}] {ch.doc_title} › {ch.section}  (knowledge/{ch.lang}/{ch.doc_id}.md)")
        snippet = ch.text.replace("\n", " ")
        print("        " + (snippet[:220] + "…" if len(snippet) > 220 else snippet))


def cmd_status(args, settings):
    from app.engine import Engine
    from app.launcher import find_kiwix_serve, find_llama_server, find_model, find_zims
    print(f"Emergency AI v{__version__} — {platform_key()}")
    from app.startup import inspect
    report = inspect(settings)
    print("  Setup state: " + report["state"].replace("_", " "))
    for item in report["missing"]:
        print("  Missing: " + item)
    if report["state"] in ("first_run", "incomplete"):
        print(f"  Included guides remain available. Use '{launcher_command()} prepare' to configure or '--resume' to repair.")
    binary, kind = find_llama_server()
    print(f"  AI engine ({kind or 'llama.cpp'}): {binary or '—'}")
    print(f"  Model: {find_model(settings) or '—'}")
    print(f"  kiwix-serve: {find_kiwix_serve() or '—'}")
    zims = find_zims()
    print(f"  ZIM libraries: {len(zims)}")
    for z in zims:
        print(f"    - {os.path.basename(z)}  ({os.path.getsize(z) / 1024 ** 3:.2f} GB)")
    st = Engine(settings).status()
    print(f"  Active AI: {st['llm'] or 'no (search mode)'}")
    print(f"  Active Kiwix: {'yes' if st['kiwix'] else 'no'}")
    for lang, s in st["knowledge"].items():
        print(f"  Guides [{lang}]: {s['docs']} documents, {s['chunks']} passages")


def cmd_prepare(args, settings):
    from app import prepare
    try:
        return prepare.run(lang=args.lang, model=args.model, zims=args.zims, oses=args.os, python=args.python,
                           yes=args.yes, search=args.search, skip_tools=args.skip_tools, archives=args.archives,
                           resume=args.resume, cuda=args.cuda, zim_languages=args.zim_languages,
                           include_english_references=args.include_english_references)
    except (ValueError, OSError) as e:
        print(f"Preparation failed: {e}", file=sys.stderr)
        return 1


def main():
    from app.upgrade_cli import ALIASES, main as upgrade_main
    if len(sys.argv) > 1 and sys.argv[1] in (*ALIASES, *ALIASES.values()):
        return upgrade_main(sys.argv[1:])
    from app.retrieval_cli import diagnose, index_libraries
    settings = load_settings()
    p = argparse.ArgumentParser(description="Emergency AI — offline knowledge and assistance when services go down")
    p.add_argument("--lang", choices=LANGS, default=settings.get("language", "en"))
    p.add_argument("--no-engines", action="store_true", help="do not start llama.cpp/kiwix-serve")
    sub = p.add_subparsers(dest="cmd")

    s = sub.add_parser("start", help="web interface")
    sharing = s.add_mutually_exclusive_group()
    sharing.add_argument("--host", help="address to bind (default: all local-network interfaces)")
    sharing.add_argument("--local-only", dest="host", action="store_const", const="127.0.0.1",
                         help="turn off local-network sharing; use this computer only")
    s.add_argument("--port", type=int)
    s.add_argument("--no-browser", action="store_true")
    s.add_argument("--no-update-check", action="store_true", help="start without an online update check")

    sub.add_parser("chat", help="terminal chat")
    a = sub.add_parser("ask", help="single question")
    a.add_argument("text", nargs="+")
    se = sub.add_parser("search", help="search the guides")
    se.add_argument("text", nargs="+")
    se.add_argument("-k", type=int, default=5)
    sub.add_parser("status", help="show installed components")
    diagnostic = sub.add_parser("diagnose-retrieval", help="inspect retrieval without model generation")
    diagnostic.add_argument("text", nargs="+")
    diagnostic.add_argument("--libraries", help="comma-separated logical library names; empty selects none")
    diagnostic.add_argument("--output", help="explicitly save diagnostic JSON (may contain private prompt text)")
    indexing = sub.add_parser("index-libraries", help="prepare selected PDF collections for offline search")
    indexing.add_argument("--libraries", required=True, help="comma-separated logical collection names")
    indexing.add_argument("--prepare-tool", action="store_true", help="explicitly download the verified optional PDF extractor")
    indexing.add_argument("--cleanup", action="store_true", help="remove generated indexes for unselected or superseded archives")

    pr = sub.add_parser("prepare", help="download model, engines and libraries (requires internet)")
    pr.add_argument("--model", help="model ID in config/models.json or 'none'")
    pr.add_argument("--zims", help="minimal | recommended | full | none")
    pr.add_argument("--zim-languages", help="Comma-separated library languages (en,pt,es), or all")
    references = pr.add_mutually_exclusive_group()
    references.add_argument("--include-english-references", dest="include_english_references", action="store_true", default=None,
                            help="Also include English reference collections in the chosen profile")
    references.add_argument("--no-include-english-references", dest="include_english_references", action="store_false")
    pr.add_argument("--archives", help="optional OLD snapshots: none (default) | all | comma-separated IDs: "
                    "wikem, wikihow-en, wikihow-es, wikihow-pt; see README for dates and sizes")
    pr.add_argument("--os", help="this | all | comma-separated list (e.g. windows-x86_64,macos-arm64)")
    pr.add_argument("--python", action="store_true", default=None, help="include portable Python")
    cuda = pr.add_mutually_exclusive_group()
    cuda.add_argument("--cuda", action="store_true", default=None,
                      help="include optional NVIDIA CUDA engine and runtime libraries for Windows/Linux")
    cuda.add_argument("--no-cuda", dest="cuda", action="store_false",
                      help="skip CUDA downloads (does not remove an installed CUDA engine)")
    pr.add_argument("--yes", action="store_true", help="skip prompts (use defaults)")
    pr.add_argument("--search", help="search the Kiwix library catalog")
    pr.add_argument("--skip-tools", action="store_true", help="download only the model and ZIMs")
    pr.add_argument("--resume", action="store_true", help="reuse saved choices; repair this platform by default")

    # Launchers forward arguments unchanged; no subcommand means start.
    argv = sys.argv[1:]
    cmds = ("start", "chat", "ask", "search", "status", "prepare", "diagnose-retrieval", "index-libraries")
    pos = next((i for i, a in enumerate(argv) if a in cmds), None)
    if pos:
        argv = [argv[pos]] + argv[:pos] + argv[pos + 1:]
    elif pos is None and not any(a in ("-h", "--help") for a in argv):
        argv = ["start"] + argv
    for token in list(argv):
        if token.startswith("--lang="):
            argv.remove(token)
            argv.insert(0, token)
    if "--lang" in argv:
        i = argv.index("--lang")
        if i + 1 < len(argv):
            lang = argv[i + 1]
            argv = argv[:i] + argv[i + 2:]
            argv = ["--lang", lang] + argv
    for flag in ("--no-engines",):
        if flag in argv:
            argv.remove(flag)
            argv.insert(0, flag)
    args = p.parse_args(argv)
    if args.lang != settings.get("language"):
        settings["language"] = args.lang

    cmd = args.cmd or "start"
    if cmd == "start" and not hasattr(args, "host"):
        args.host, args.port, args.no_browser = None, None, False
    dispatch = {"start": cmd_start, "chat": cmd_chat, "ask": cmd_ask, "search": cmd_search,
     "status": cmd_status, "prepare": cmd_prepare, "diagnose-retrieval": diagnose,
     "index-libraries": index_libraries}[cmd]
    from app.config import ROOT
    from upgrade_recovery import maintenance_lock, pending
    if cmd in ('start', 'chat', 'ask', 'prepare', 'index-libraries'):
        try:
            with maintenance_lock(ROOT, shared=cmd in ('start', 'chat', 'ask'), reuse=True):
                unfinished = pending(ROOT)
                if unfinished:
                    print('Recover interrupted upgrade before starting: ./run.sh --rollback ' + unfinished[0])
                    return 1
                return dispatch(args, settings)
        except RuntimeError as exc:
            print(str(exc))
            return 1
    return dispatch(args, settings)


if __name__ == "__main__":
    sys.exit(main())
