## Create User
```js
use admin;

db.createUser({
  user: "admin",
  pwd: "<password>",
  roles: [ { role: "root", db: "admin" } ]
});
```

## Backup
```shell
docker run --rm mongo:4.4.19 mongodump --uri=mongodb://<username>:<password>@<host>:<port>/?authSource=admin --db=example --archive --gzip > example.gz
```

## Restore
```shell
docker run --rm -i mongo:4.4.19 mongorestore --uri="mongodb://<username>:<password>@<host>:<port>/?authSource=admin" --nsInclude="example.*" --archive --gzip --drop < example.gz
```