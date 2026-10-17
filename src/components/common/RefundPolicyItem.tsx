"use client";

import {  RefundPolicyItemProps } from '@/types/props';
import parse from 'html-react-parser';

export default function RefundPolicyItem({ policyText }: RefundPolicyItemProps) {

  return (
    <article className="faq-accordion__item">
      <div className="faq-accordion__answer" hidden={false}>
        {parse(policyText)}
      </div>
    </article>
  );
}
