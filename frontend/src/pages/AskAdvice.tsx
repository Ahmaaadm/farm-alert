// "Get advice" (/ask), only when logged in.
// Left: write a short question (or pick an example) and press Ask.
// Right: your questions with the assistant's answers, newest first.
// Questions that aren't about farming get a short "sorry" instead of an answer.
// The answers come from the AI on the server, so this page doesn't work in offline mode.
import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { askQuestion, getQuestions } from "../api/client";
import Icon from "../components/Icon";
import { ErrorBox, Loading } from "../components/Status";
import type { Question } from "../types";

const MAX_LEN = 300;   // same limit as the server

// A date and time like "12 Nov 2026, 14:05" in the page language.
function when(iso: string, lang: string): string {
  const locale = lang === "ar" ? "ar-LB" : "en-GB";
  return new Date(iso).toLocaleString(locale,
    { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

export default function AskAdvice() {
  const { t, i18n } = useTranslation();
  const lang = i18n.language === "ar" ? "ar" : "en";   // the answer is written in the page language
  const queryClient = useQueryClient();
  const [question, setQuestion] = useState("");

  // my last questions, and how many I can still ask today
  const list = useQuery({ queryKey: ["questions"], queryFn: getQuestions, retry: false });

  // "Ask": send the question, then reload the list (the new one shows on top)
  const ask = useMutation({
    mutationFn: (q: string) => askQuestion(q, lang),
    onSuccess: () => {
      setQuestion("");
      queryClient.invalidateQueries({ queryKey: ["questions"] });
    },
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();   // stop the browser from reloading the page
    if (question.trim().length >= 3) ask.mutate(question.trim());
  };

  const examples = t("ask.examples", { returnObjects: true }) as string[];
  const items = list.data?.items ?? [];
  const noneLeft = list.data ? list.data.left_today <= 0 : false;

  // offline mode: the assistant needs the server
  const offline = (list.error as { status?: number } | null)?.status === 503;

  return (
    <div className="space-y-5">
      {/* title */}
      <div>
        <h1 className="text-2xl lg:text-3xl font-bold text-ink">{t("ask.title")}</h1>
        <p className="text-black/60 mt-1">{t("ask.subtitle")}</p>
      </div>

      {offline ? (
        <div className="card text-center py-12 text-black/60">
          <span className="mx-auto mb-3 grid place-items-center h-14 w-14 rounded-2xl bg-brand-light text-brand"><Icon name="chat" size={28} /></span>
          {t("ask.offline")}
        </div>
      ) : (
        <div className="grid gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
          {/* left: the question box and the examples */}
          <div className="space-y-4 self-start lg:sticky lg:top-24">
            <form onSubmit={submit} className="card space-y-3">
              <h2 className="card-title !mb-0"><Icon name="chat" />{t("ask.title")}</h2>
              <textarea value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={MAX_LEN} rows={4}
                        placeholder={t("ask.placeholder")} className="input resize-none" data-testid="ask-box" />
              <div className="flex items-center gap-3 text-xs text-black/50">
                {/* how many new questions are left today */}
                {list.data && <span className="me-auto">{t("ask.left", { n: list.data.left_today, limit: list.data.limit })}</span>}
                <span className="ms-auto tabular-nums" dir="ltr">{question.length}/{MAX_LEN}</span>
              </div>
              <button type="submit" disabled={question.trim().length < 3 || ask.isPending || noneLeft}
                      className="btn-primary w-full py-3">
                <Icon name="spark" />{ask.isPending ? t("ask.asking") : t("ask.ask")}
              </button>
              {ask.isError && <ErrorBox error={ask.error} />}
              <p className="text-xs text-black/50">{t("ask.rules")}</p>
            </form>

            {/* example questions: a click puts it in the box */}
            <div className="card">
              <h3 className="text-sm font-semibold text-black/70 mb-2">{t("ask.examplesTitle")}</h3>
              <div className="flex flex-col gap-2">
                {examples.map((ex) => (
                  <button key={ex} type="button" onClick={() => setQuestion(ex)}
                          className="text-start text-sm rounded-xl bg-brand-light px-3 py-2 hover:bg-brand-light/60">
                    {ex}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* right: my questions and the answers */}
          <section className="space-y-3">
            {list.isLoading && <Loading />}
            {list.isError && <ErrorBox error={list.error} />}
            {ask.isPending && <Loading />}

            {list.data && items.length === 0 && !ask.isPending && (
              <div className="card text-center py-12 text-black/60">
                <span className="mx-auto mb-3 grid place-items-center h-14 w-14 rounded-2xl bg-brand-light text-brand"><Icon name="chat" size={28} /></span>
                {t("ask.empty")}
              </div>
            )}

            {items.map((item) => <QuestionCard key={item.id} item={item} lang={lang} />)}

            {items.length > 0 && (
              <p className="text-xs text-black/50">
                {t("ask.note")} <Link to="/check" className="underline">{t("nav.check")}</Link>
              </p>
            )}
          </section>
        </div>
      )}
    </div>
  );
}

// One question and its answer.
function QuestionCard({ item, lang }: { item: Question; lang: string }) {
  const { t } = useTranslation();
  return (
    <article className="card space-y-3" data-testid="question">
      {/* the question */}
      <div className="flex gap-3">
        <span className="grid place-items-center h-9 w-9 shrink-0 rounded-xl bg-black/5 text-black/60"><Icon name="user" size={18} /></span>
        <div className="min-w-0">
          <p className="text-xs text-black/50">{t("ask.you")} · {when(item.created_at, lang)}</p>
          <p className="font-medium">{item.question}</p>
        </div>
      </div>
      {/* the answer, or "sorry" when the question wasn't about farming */}
      <div className="flex gap-3">
        <span className="grid place-items-center h-9 w-9 shrink-0 rounded-xl bg-brand text-white"><Icon name="leaf" size={18} /></span>
        <div className="min-w-0 rounded-xl bg-brand-light px-3 py-2 flex-1">
          <p className="text-xs text-black/50">
            {t("ask.assistant")}
            {item.cached && <span> · {t("ask.saved")}</span>}
          </p>
          {item.on_topic && item.answer
            ? <p className="whitespace-pre-line leading-relaxed">{item.answer}</p>
            : <p className="text-black/60 italic">{t("ask.offTopic")}</p>}
        </div>
      </div>
    </article>
  );
}
