#!/bin/sh
# Jednorazowa konfiguracja SonarQube: zmiana domyslnego hasla admina i token dla Jenkinsa.
# Token trafia do wspolnego wolumenu, ktory Jenkins widzi jako /run/sonar/token.
set -u

echo "Czekam na SonarQube pod $SONAR_URL ..."
until curl -sf "$SONAR_URL/api/system/status" | grep -q '"status":"UP"'; do
  sleep 5
done
echo "SonarQube dziala."

# Przy pierwszym starcie haslo to admin/admin - zmieniamy je (przy kolejnych starcie ten krok sie nie powiedzie i to OK).
curl -s -o /dev/null -u admin:admin -X POST \
  "$SONAR_URL/api/users/change_password" \
  --data-urlencode "login=admin" \
  --data-urlencode "previousPassword=admin" \
  --data-urlencode "password=$SONAR_ADMIN_PASSWORD"

# Nowy token dla Jenkinsa (stary o tej nazwie jest najpierw usuwany).
curl -s -o /dev/null -u "admin:$SONAR_ADMIN_PASSWORD" -X POST \
  "$SONAR_URL/api/user_tokens/revoke" --data-urlencode "name=jenkins"

TOKEN=$(curl -s -u "admin:$SONAR_ADMIN_PASSWORD" -X POST \
  "$SONAR_URL/api/user_tokens/generate" --data-urlencode "name=jenkins" \
  | sed -n 's/.*"token":"\([^"]*\)".*/\1/p')

if [ -z "$TOKEN" ]; then
  echo "Nie udalo sie wygenerowac tokenu SonarQube" >&2
  exit 1
fi

printf '%s' "$TOKEN" > /shared/token
chmod 644 /shared/token
echo "Token SonarQube zapisany w wolumenie sonar_shared."
