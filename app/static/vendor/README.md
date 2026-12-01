# Third-party front-end files

Bootstrap is loaded from the jsDelivr CDN in `templates/base.html` for now.

Before the live demo, put a local copy here so the app works without internet:

```
static/vendor/bootstrap/css/bootstrap.min.css
static/vendor/bootstrap/js/bootstrap.bundle.min.js
```

(Bootstrap 5.3.3, from https://getbootstrap.com/docs/5.3/getting-started/download/)
and switch the two tags in `base.html` to `url_for('static', filename='vendor/bootstrap/...')`.
