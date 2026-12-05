# Fish completion for ``askill``.
#
# Install:
#   cp completion/askill.fish ~/.config/fish/completions/
#
# Smart-ish: subcommands + per-cmd flags are real; skill / product short
# names are pulled live from the CLI at completion time.

function __askill_skill_names
    command -v askill >/dev/null 2>&1 || return
    askill list --quiet 2>/dev/null | string match -rg '^  (\S+)'
end

function __askill_product_shorts
    command -v askill >/dev/null 2>&1 || return
    askill products --json 2>/dev/null | python -c 'import json,sys; [print(p["short"]) for p in json.load(sys.stdin)]' 2>/dev/null
end

function __askill_global_flags
    echo --quiet -q --json
end

# Top-level subcommand dispatch.
function __askill_needs_command
    set -l cmd (commandline -opc)
    [ (count $cmd) -eq 1 ]
end

function __askill_using_command
    set -l cmd (commandline -opc)
    [ (count $cmd) -ge 2 ]
end

# --- subcommands ---------------------------------------------------------

set -l subcmds \
    status 'Show installation status across products' \
    sync   'Sync skill(s) to all products' \
    list   'List skills in central repository' \
    install 'Install a skill (path / GitHub URL / skills.sh shorthand)' \
    bundle 'Export a manifest for team / multi-machine sync' \
    get    'Preview a skill without installing it' \
    doctor 'Environment & repository health diagnostics' \
    rollback 'Restore the pre-update snapshot of a skill' \
    remove 'Remove a skill from all products' \
    pack   'Package a skill as .zip for DuMate' \
    adopt  'Adopt skills from one platform (or all) into the central repo' \
    audit  'Security audit of skill(s) in central repo' \
    search 'Search skills.sh; N installs that result' \
    new    'Scaffold a new skill in the central repository' \
    publish 'Publish a skill from the central repo to a git repository' \
    verify 'Check skills against the agentskills.io spec' \
    watch  'Watch central repo; auto-sync changes' \
    update 'Check/apply updates for tracked skills' \
    upgrade 'Upgrade the skillshuttle CLI itself from PyPI' \
    uninstall 'Remove skillshuttles own links from all products' \
    drift  'Report product-dir skills that diverge from the central repo' \
    products 'List all supported products' \
    version 'Show version'

complete -c askill -n '__askill_needs_command' -a "$subcmds" -f

# --- global flags ---------------------------------------------------------

complete -c askill -l quiet -s q -d 'Suppress non-essential output'
complete -c askill -l json -d 'Emit machine-readable JSON'

# --- per-command flags + positionals ------------------------------------

complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = sync' \
    -l force -d 'Overwrite differing real dirs (conflicts)'

complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = install' \
    -l sync -d 'Also sync to all products after install'
complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = install' \
    -l audit -d 'Print the full audit report after install'
complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = install' \
    -l no-audit -d 'Skip the default spec + security checks'

complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = watch' \
    -l interval -d 'Poll/fallback seconds'

complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = update' \
    -l check -d 'Only check for updates, don'\''t apply'

complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = search' \
    -l install -d 'Install the Nth result'

complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = uninstall' \
    -l dry-run -d 'Print the plan and change nothing'
complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = uninstall' \
    -l yes -d 'Skip the confirmation prompt'

complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = bundle' \
    -l output -d 'Manifest path'
complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = bundle' \
    -l external-only -d 'Only git-sourced skills'

complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = get' \
    -l dir -d 'Copy the full skill folder to a temp path'
complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = get' \
    -l list -d 'List skills available in the repo'

complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = doctor' \
    -l fix -d 'Print a repair plan (dry-run by default)'
complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = doctor' \
    -l apply -d 'Execute the automatic repairs'

complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = rollback' \
    -l list -d 'List skills that have a rollback snapshot'

complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = upgrade' \
    -l check -d 'Only compare against PyPI, do not upgrade'

# Skill-name positionals (single arg).
for cmd in status remove pack verify update rollback
    complete -c askill -n "__askill_using_command && test (commandline -opc)[2] = $cmd" \
        -a "(__askill_skill_names)" -f
end

# drift: the optional positional is a product short name.
complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = drift' \
    -a "(__askill_product_shorts)" -f

# adopt: first positional = platform, second = skill.
complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = adopt && test (count (commandline -opc)) -eq 3' \
    -a "all (__askill_product_shorts)"
complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = adopt && test (count (commandline -opc)) -ge 4' \
    -a "(__askill_skill_names)" -f

# install: paths (no enumeration, fish handles ``file`` style).
complete -c askill -n '__askill_using_command && test (commandline -opc)[2] = install' \
    -F