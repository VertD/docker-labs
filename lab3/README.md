# ЛР 3 · Nextcloud в Kubernetes

Развернул Nextcloud и PostgreSQL в локальном кластере kind. Для проверки использовал пространство имён `lab3-test`.

## Манифесты

- [config.yaml](manifests/config.yaml) и [secret.yaml](manifests/secret.yaml) — PostgreSQL использует только `postgres-config` и `postgres-credentials`. Nextcloud и его init-контейнер получают параметры подключения из `nextcloud-config` и `nextcloud-credentials`. Только основной контейнер получает `nextcloud-admin`.
- [postgres.yaml](manifests/postgres.yaml) — создал Deployment и Service `postgres`. Готовность базы проверяет `pg_isready`. Данные хранятся в `emptyDir`.
- [nextcloud.yaml](manifests/nextcloud.yaml) — создал Deployment, Service и PVC для файлов и конфигурации Nextcloud. Перед запуском init-контейнер выполняет `SELECT 1` до первого успешного ответа PostgreSQL. Для `startupProbe` и `livenessProbe` используем `/status.php`, для `readinessProbe` — `/index.php/login`.

Имя базы, логин и учебный пароль в настройках Nextcloud и PostgreSQL должны совпадать.

## Запуск и проверка

Нужны Docker, kind и kubectl. Команды выполняются из корня репозитория. Если кластер `docker-labs` уже запущен, пропускаем первую команду.

```bash
kind create cluster --name docker-labs --image kindest/node:v1.34.0
kind export kubeconfig --name docker-labs
kubectl create namespace lab3-test
kubectl apply -f lab3/manifests/ -n lab3-test
kubectl rollout status deployment/nextcloud -n lab3-test --timeout=300s
kubectl get deploy,pod,svc,pvc,configmap,secret -n lab3-test
```

Оба Pod готовы (`1/1`), том Nextcloud подключён (`Bound`). На скриншоте показан первый запуск до выделения отдельного Secret `nextcloud-credentials`.

![Ресурсы Kubernetes в lab3-test](screenshots/resources.png)

Открываем доступ к Nextcloud и оставляем команду работать.

```bash
kubectl port-forward svc/nextcloud 8085:80 -n lab3-test
```

В другом терминале проверяем статус установки. В ответе видим `"installed": true` и `"maintenance": false`.

```bash
curl -s http://127.0.0.1:8085/status.php | python3 -m json.tool
```

![Ответ Nextcloud на запрос к status.php](screenshots/nextcloud-status.png)

Открываем [страницу входа](http://127.0.0.1:8085/login) и входим как `lab-admin` с паролем из `nextcloud-admin`.

![Страница входа в Nextcloud](screenshots/nextcloud-login.png)

После входа открывается панель с рекомендованными файлами.

![Панель Nextcloud после входа](screenshots/nextcloud-dashboard.png)

## Ответы на вопросы

**Важен ли порядок применения манифестов?**

Манифесты можно применить одной командой. Kubernetes примет Deployment до создания ConfigMap и Secret, но контейнеры с обязательными ссылками на них запустятся только после их появления. Готовности PostgreSQL дождётся init-контейнер Nextcloud.

**Что произойдёт, если уменьшить число реплик PostgreSQL до нуля, вернуть одну и снова войти в Nextcloud?**

При удалении Pod исчезнет и его `emptyDir`. Новый Pod создаст пустую базу. На PVC Nextcloud останется конфигурация установленного приложения, но в базе уже не будет таблиц и пользователей. Войти в прежнюю учётную запись не получится. При проверке после пересоздания Pod таблица `oc_migrations` исчезла. Чтобы сохранять данные PostgreSQL между запусками Pod, для базы нужен отдельный постоянный том.
