# ЛР 4 · TrailNotes в Kubernetes

Развернул TrailNotes и PostgreSQL в кластере kind из ЛР 3. Для каждого сервиса создал отдельные Deployment и Service в пространстве имён `lab4-test`.

- [TrailNotes](manifests/trailnotes.yaml) и init-контейнер `init-schema` используют один образ. Перед запуском приложения `init-schema` создаёт таблицу `notes`. Liveness-проба проверяет HTTP-сервер через `/livez`, readiness-проба — доступность таблицы через `/readyz`.
- [PostgreSQL](manifests/postgres.yaml) хранит данные на постоянном томе с PVC `postgres-data`.
- У каждого сервиса свои [ConfigMap](manifests/config.yaml) и [Secret](manifests/secret.yaml). TrailNotes и `init-schema` используют `trailnotes-config` и `trailnotes-credentials`, PostgreSQL — `postgres-config` и `postgres-credentials`. Имя базы, логин и учебный пароль в обеих парах должны совпадать.
- Оба Pod получили метку `app.kubernetes.io/part-of: trailnotes`. Метка `app.kubernetes.io/component` различает приложение (`web`) и базу (`database`).

## Запуск

Из корня репозитория собираем образ по [Dockerfile из ЛР 2](../lab2/Dockerfile) и загружаем его в кластер. При `imagePullPolicy: Never` Kubernetes использует локальный образ на узле.

```bash
kind export kubeconfig --name docker-labs
docker build -f lab2/Dockerfile -t trailnotes:lab4 .
kind load docker-image trailnotes:lab4 --name docker-labs
kubectl create namespace lab4-test
kubectl apply -f lab4/manifests/ -n lab4-test
kubectl -n lab4-test rollout status deployment/trailnotes --timeout=300s
```

## Проверка

```bash
kubectl -n lab4-test get deployment,pod,service
kubectl -n lab4-test get pvc
kubectl -n lab4-test logs deployment/trailnotes -c init-schema
```

Оба Pod готовы (`1/1`), PVC в состоянии `Bound`. В логах init-контейнера видно сообщение `Notes schema is ready`.

![Ресурсы Kubernetes и лог init-контейнера в lab4-test](service.png)

В отдельном терминале запускаем перенаправление порта.

```bash
kubectl -n lab4-test port-forward svc/trailnotes 8084:8080
```

Открываем [TrailNotes](http://localhost:8084) и добавляем два маршрута.

![Маршруты «тропа» и «лесная чаща» в TrailNotes](trailnotes.png)

Проверяем содержимое таблицы `notes` в PostgreSQL.

```bash
kubectl exec deployment/postgres -n lab4-test -- \
  psql -U trailnotes -d trailnotes -c "SELECT * FROM notes;"
```

В базе видны обе записи из веб-интерфейса.

![Результат SELECT из таблицы notes с двумя маршрутами](db.png)

При остановке PostgreSQL `/readyz` вернул HTTP 503, а `/livez` — HTTP 200. После пересоздания Pod базы записи сохранились на постоянном томе.
