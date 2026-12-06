# Restaurant Kitchen Monitoring — Dashboard Pack

## 1. انسخي الملفات
انسخي فولدر `dashboard` وفولدر `sql` وملف `docker-compose.dashboard.yaml` إلى جذر المشروع:
`C:\Users\HP\restaurant-kitchen-monitoring`

## 2. شغلي SQL
```powershell
Get-Content .\sql\03_dashboard_views.sql | docker compose exec -T postgres psql -U postgres -d kitchen_db
```

## 3. شغلي Dashboard
```powershell
docker compose -f docker-compose.yaml -f docker-compose.dashboard.yaml up -d --build dashboard
```

## 4. افتحي
```text
http://localhost:8501
```

## ملاحظة
`active_queue_orders` ستكون صفرًا مع البيانات التاريخية المكتملة.
