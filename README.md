# Контейнеризация · TrailNotes

TrailNotes — журнал пеших маршрутов. Пользователь вводит название и описание маршрута, а на странице появляются последние 100 записей.

## [Лабораторная работа 1. Dockerfile](lab1/README.md)

Собираем два образа одного приложения, сравниваем Dockerfile и проверяем, что записи SQLite сохраняются после пересоздания контейнера.

- [HTTP-сервер и работа с SQLite](trailnotes/__main__.py)
- [Веб-интерфейс](trailnotes/index.html)
- [Dockerfile с ошибками](lab1/Dockerfile.bad) и [исправленный вариант](lab1/Dockerfile)

## [Лабораторная работа 2. Docker Compose](lab2/README.md)

Запускаем TrailNotes с PostgreSQL. Одноразовый контейнер создаёт таблицу перед стартом веб-сервера. [Конфигурация Compose](lab2/docker-compose.yml) и [Dockerfile](lab2/Dockerfile).
