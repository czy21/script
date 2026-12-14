FROM nginx:{{ param_role_version }}-alpine
RUN mv /etc/nginx/conf.d/default.conf /etc/nginx/conf.d/default.conf.bak
COPY ./nginx.conf /etc/nginx/conf.d/app.conf

WORKDIR /usr/share/nginx/html