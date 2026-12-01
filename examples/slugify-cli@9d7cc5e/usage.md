# slugify-cli 사용법

- 저장소: https://github.com/sindresorhus/slugify-cli @ `9d7cc5e95668085d73dd4229d8bb0365f4f32144`
- 판정: **verified** — 설치 통과, 시연 4단계 중 4단계 통과
- 실행 환경: podman 6.0.1, 런타임 default, 네트워크 설치 `allowlist:npm,github` / 실행 `none`

## install

```sh
$ npm install --omit=dev --no-audit --no-fund && npm install -g .
```


## 도움말과 옵션 확인

```sh
$ slugify --help
  Slugify a string

  Usage
    $ slugify <string>

  Options
    --separator=<string>           Word separator [Default: -]
    --no-lowercase                 Don’t make the slug lowercase
    --no-decamelize                Don’t convert camelCase to separate words
    --preserve-leading-underscore  If your string starts with an underscore, it will be preserved in the slugified string

  Examples
    $ slugify 'Déjà Vu!'
    deja-vu
    $ slugify 'Unicorns & Rainbows' --separator='_'
    unicorns_and_rainbows
```

![help](shots/01-help.raw.png)

## 악센트·기호를 URL용 슬러그로

```sh
$ slugify 'Déjà Vu!'
deja-vu
```

![basic](shots/02-basic.raw.png)

## --separator로 구분자 바꾸기

```sh
$ slugify 'Unicorns & Rainbows' --separator='_'
unicorns_and_rainbows
```

![separator](shots/03-separator.raw.png)

## 대소문자·camelCase 유지 옵션

```sh
$ slugify 'fooBar Baz' --no-lowercase --no-decamelize
fooBar-Baz
```

![no-lowercase](shots/04-no-lowercase.raw.png)
