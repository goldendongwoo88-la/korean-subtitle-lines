# korean-subtitle-lines

한국어 자막을 1~2줄 화면으로 자연스럽게 나누는 작은 파이썬 도구예요. 외부 라이브러리 없이 돌아가고, [kiwipiepy](https://github.com/bab2min/kiwipiepy)가 있으면 형태소 품사를 보고 더 자연스럽게 끊어요.

A small Python module that splits Korean subtitle text into 1–2 line screens. Pure standard library; if [kiwipiepy](https://github.com/bab2min/kiwipiepy) is installed it uses part-of-speech tags for better breaks.

## 하는 일 / What it does

- 한 문장 = 자막 한 장(한 줄 또는 두 줄). 세 줄은 만들지 않아요.
- 쉼표나 「~고·~며·~는데·~지만」 같은 연결 어미 뒤에서 먼저 끊어요.
- 낱말 중간에서는 절대 끊지 않아요.
- 이어지는 말은 한 줄에 묶어요: 「열세 명」, 「붉은 피가」, 「할 수 있어요」, 「넣어 봤는데」.
- 화면 폭은 한글 1, 띄어쓰기 0.35, 문장부호 0.4, 영숫자 0.6 으로 셈해요.

- One sentence per screen, at most two lines.
- Prefers breaks after commas and clause-ending suffixes.
- Never breaks inside a word.
- Keeps bound phrases together (number + counter, adjective + noun, `~ㄹ 수 있다`, auxiliary verbs).

## 쓰는 법 / Usage

```python
from korean_subtitle_lines import screens, ass_screens, cap_chunks, limit_for

screens('맏며느리 얼굴은 환해졌고, 둘째는 저도 모르게 주판알을 딱 튕겼습니다.', 26)
# [['맏며느리 얼굴은 환해졌고,', '둘째는 저도 모르게 주판알을 딱 튕겼습니다.']]

ass_screens('그날 밤도 열세 명의 아이들이 모였습니다.', 12)
# ['그날 밤도 열세 명의\\N아이들이 모였습니다.']   # ASS 자막용 (WrapStyle: 2)

cap_chunks('가족 중에 한 명만 있어도 돈이 풀려요.', 14)
# ['가족 중에 한 명만 있어도', '돈이 풀려요.']   # 한 줄씩 차례로 뜨는 자막 조각

limit_for(1080, 60, 40, 40)   # 화면 폭·글자 크기로 한 줄 한도 계산
```

## 시험 / Self-test

```
python korean_subtitle_lines.py
```

마지막 줄에 `통과` 가 나오면 됩니다. / Prints `통과` ("passed") when all checks pass.

## 허가 / License

MIT
