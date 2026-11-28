#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 0 ]]; then
    printf '用法  在生产服务器的项目目录执行 %s\n' "$0"
    [[ $# == 1 && $1 == --help ]]
    exit
fi

cd "$(dirname "$0")"
app_user=${DEPLOY_USER:-www}
export npm_config_registry=${npm_config_registry:-https://registry.npmjs.org/}
for command in git go node npm pnpm python3 rsync flock runuser; do
    if ! command -v "$command" >/dev/null; then
        printf '缺少部署依赖 %s\n' "$command" >&2
        exit 1
    fi
done
runuser -u "$app_user" -- test -r .env
install -d -o "$app_user" bin storage storage/logs
runuser -u "$app_user" -- test -w storage
exec 9>storage/deploy.lock
if ! flock -n 9; then
    echo '已有发布正在执行' >&2
    exit 1
fi

revision=$(git rev-parse --verify HEAD)
if ! git diff --quiet HEAD --; then
    echo '项目有未提交的改动，请先确认发布内容' >&2
    exit 1
fi
source_dir=$(mktemp -d)
backup_dir=
binary_changed=0
assets_changed=0
reload_attempted=0
restart_attempted=0
embedding_attempted=0
manager_pid=
release_complete=0
asset_paths=(admin/dist public/docs docs/prismgo/zh_CN)

run() {
    runuser -u "$app_user" -- ./bin/dawn-simple "$@"
}

services_ready() {
    run dawn:start "$1" status --json | python3 -c '
import json, sys
report = json.load(sys.stdin)
states = {service["name"]: service["state"] for service in report["services"]}
raise SystemExit(
    (bool(sys.argv[2]) and str(report["pid"]) != sys.argv[2])
    or any(states.get(name) != "running" for name in sys.argv[1].split(","))
)
' "$1" "$manager_pid"
}

rollback() {
    local failed=0 restored=1 path
    echo '发布失败，正在恢复发布前的程序、资源和服务' >&2
    if [[ -n $manager_pid ]]; then
        # 只停止本次发布拉起的管理器
        if [[ $(ps -p "$manager_pid" -o command=) == './bin/dawn-simple dawn:start http,ws,cron,horizon' ]]; then
            kill -TERM "$manager_pid" || failed=1
            for ((attempt = 0; attempt < 30; attempt++)); do
                [[ $(ps -p "$manager_pid" -o command=) == './bin/dawn-simple dawn:start http,ws,cron,horizon' ]] || break
                sleep 1
            done
            if [[ $(ps -p "$manager_pid" -o command=) == './bin/dawn-simple dawn:start http,ws,cron,horizon' ]]; then
                failed=1
            fi
        fi
    elif ((embedding_attempted)) && [[ -z $embedding_service ]]; then
        run dawn:start embedding stop || failed=1
    fi
    if [[ -f $backup_dir/dawn-simple ]]; then
        cp -p "$backup_dir/dawn-simple" bin/.dawn-simple.new &&
            mv -f bin/.dawn-simple.new bin/dawn-simple || restored=0
    elif [[ -e bin/dawn-simple ]]; then
        unlink bin/dawn-simple || restored=0
    fi
    if ((assets_changed)); then
        for path in "${asset_paths[@]}"; do
            mkdir -p "$path" &&
                rsync -a --delete "$backup_dir/$path/" "$path/" || failed=1
            if [[ ! -f $backup_dir/$path.present ]]; then
                rmdir "$path" || failed=1
            fi
        done
    fi
    if ((!restored)); then
        failed=1
    elif ((reload_attempted)); then
        run dawn:start "$http_services" reload && services_ready "$http_services" || failed=1
    fi
    if ((restored && restart_attempted)); then
        run dawn:start "$worker_services" restart && services_ready "$worker_services" || failed=1
    fi
    if ((failed)); then
        printf '回滚未全部完成，备份保留在 %s\n' "$backup_dir" >&2
    else
        echo '已恢复发布前的程序、资源和服务状态' >&2
    fi
    return "$failed"
}

finish() {
    local status=$?
    trap - EXIT
    trap '' INT TERM
    set +e
    if ((binary_changed && !release_complete)); then
        rollback || backup_dir=
    fi
    if [[ -f bin/.dawn-simple.new ]]; then
        unlink bin/.dawn-simple.new
    fi
    if [[ -n $backup_dir ]]; then
        python3 -c 'import shutil, sys; shutil.rmtree(sys.argv[1])' "$backup_dir"
    fi
    git worktree remove --force "$source_dir" || rmdir "$source_dir"
    exit "$status"
}
trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

git worktree add --detach "$source_dir" "$revision"
git -C "$source_dir" submodule update --init --recursive
test -f "$source_dir/docs/prismgo/zh_CN/installation.md"

npm --prefix "$source_dir/tools" ci
(
    cd "$source_dir/admin"
    pnpm install --frozen-lockfile
    pnpm build
)
(
    cd "$source_dir/docs"
    pnpm install --frozen-lockfile
    pnpm build:all
)
(
    cd "$source_dir"
    GOWORK=off CGO_ENABLED=0 go build -mod=readonly -trimpath -o dawn-simple .
)
test "$(git rev-parse --verify HEAD)" = "$revision"
git diff --quiet HEAD --

backup_dir=$(mktemp -d "$PWD/storage/deploy.XXXXXX")
if [[ -e bin/dawn-simple ]]; then
    cp -p bin/dawn-simple "$backup_dir/dawn-simple"
fi
for path in "${asset_paths[@]}"; do
    mkdir -p "$backup_dir/$path"
    if [[ -d $path ]]; then
        rsync -a "$path/" "$backup_dir/$path/"
        touch "$backup_dir/$path.present"
    fi
done

install -o "$app_user" -m 755 "$source_dir/dawn-simple" bin/.dawn-simple.new
check_schema() {
    runuser -u "$app_user" -- ./bin/.dawn-simple.new dawn:schema check --json | python3 -c '
import json, sys
safe = {"create_table", "add_column", "add_index", "table_comment"}
blocked = [change for change in (json.load(sys.stdin)["changes"] or [])
           if change["risk"] or change["action"] not in safe]
for change in blocked:
    print("自动发布无法同步不兼容的结构变更", change["action"], change["table"], change.get("name", ""), file=sys.stderr)
raise SystemExit(bool(blocked))
'
}
check_schema
existing_manager=0
http_services=
worker_services=
embedding_service=
if manager_status=$(runuser -u "$app_user" -- ./bin/.dawn-simple.new dawn:start all status --json 2>/dev/null); then
    existing_manager=1
    if [[ ! -x $backup_dir/dawn-simple ]]; then
        echo '服务管理器正在运行，缺少可回滚的上一版程序' >&2
        exit 1
    fi
    wanted=$(python3 -c '
import json, sys
names = {service["name"] for service in json.load(sys.stdin)["services"] if service["wanted"]}
groups = ("http,ws", "cron,horizon", "embedding")
print("|".join(",".join(name for name in group.split(",") if name in names) for group in groups))
' <<< "$manager_status")
    IFS='|' read -r http_services worker_services embedding_service <<< "$wanted"
fi
runuser -u "$app_user" -- ./bin/.dawn-simple.new dawn:install --force --no-interaction
check_schema
runuser -u "$app_user" -- ./bin/.dawn-simple.new dawn:schema sync --force --no-interaction

binary_changed=1
mv -f bin/.dawn-simple.new bin/dawn-simple
if ((existing_manager)); then
    if [[ -n $http_services ]]; then
        reload_attempted=1
        run dawn:start "$http_services" reload
    fi
    if [[ -n $worker_services ]]; then
        restart_attempted=1
        run dawn:start "$worker_services" restart
    fi
    core_services=$http_services
    if [[ -n $worker_services ]]; then
        core_services=${core_services:+$core_services,}$worker_services
    fi
else
    core_services=http,ws,cron,horizon
    manager_pid=$(runuser -u "$app_user" -- bash -c \
        'nohup ./bin/dawn-simple dawn:start http,ws,cron,horizon >>storage/logs/manager.log 2>&1 </dev/null & echo "$!"' 9>&-)
fi

if [[ -n $core_services ]]; then
    for ((attempt = 0; attempt < 30; attempt++)); do
        if services_ready "$core_services" 2>/dev/null; then
            break
        fi
        sleep 1
    done
    if ! services_ready "$core_services"; then
        run dawn:start all status
        exit 1
    fi
fi
assets_changed=1
mkdir -p docs/prismgo/zh_CN admin/dist/assets public/docs
rsync -rlt --delay-updates --delete-delay "$source_dir/docs/prismgo/zh_CN/" docs/prismgo/zh_CN/
rsync -rlt --delay-updates "$source_dir/admin/dist/assets/" admin/dist/assets/
rsync -rlt --delay-updates --exclude='/assets/' "$source_dir/admin/dist/" admin/dist/
rsync -rlt --delay-updates "$source_dir/public/docs/" public/docs/

run dawn:embedding install --no-interaction
embedding_attempted=1
run dawn:start embedding
echo '等待向量模型就绪'
for ((attempt = 0; attempt < 180; attempt++)); do
    if services_ready embedding; then
        run app:support-docs --index --no-interaction
        if [[ -n $core_services ]]; then
            services_ready "$core_services"
        fi
        services_ready embedding
        run dawn:start all status
        release_complete=1
        printf '应用已发布 %s\n' "$revision"
        exit 0
    fi
    sleep 5
done
echo '向量模型未在15分钟内就绪，请查看服务日志' >&2
exit 1
