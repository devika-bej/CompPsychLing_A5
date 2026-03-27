#!/usr/bin/env python3

import sys
import math
from collections import defaultdict


class Rule:
    def __init__(self, prob, lhs, rhs):
        self.prob = prob
        self.weight = -math.log2(prob)
        self.lhs = lhs
        self.rhs = tuple(rhs)


class State:
    def __init__(self, index, lhs, rhs, dot, weight, backpointer=None, end_idx=None):
        self.index = index
        self.end_idx = end_idx
        self.lhs = lhs
        self.rhs = rhs
        self.dot = dot
        self.weight = weight
        self.backpointer = backpointer or []

    @property
    def is_complete(self):
        return self.dot == len(self.rhs)

    @property
    def signature(self):

        return (self.index, self.lhs, tuple(self.rhs), self.dot)


def parse_grammar(gr_file):
    grammar = defaultdict(list)
    with open(gr_file, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            line = line.split()
            prob = float(line[0])
            lhs = line[1]
            rhs = line[2:]
            grammar[lhs].append(Rule(prob, lhs, rhs))
        return grammar


def parse_sentences(sent_file):
    with open(sent_file, "r") as f:
        sentences = []
        for line in f:
            line = line.strip()
            if not line:
                continue
            words = line.split()
            sentences.append(words)
    return sentences


def add_state(chart_col, new_state, agenda):
    
    sig = new_state.signature
    if sig in chart_col:

        if new_state.weight < chart_col[sig].weight:
            chart_col[sig] = new_state
            agenda.append(new_state)
    else:
        chart_col[sig] = new_state
        agenda.append(new_state)


def predict(j, x, grammar, chart, agenda):
    for rule in grammar.get(x, []):

        new_state = State(j, x, rule.rhs, 0, rule.weight, end_idx=j)
        add_state(chart[j], new_state, agenda)


def scan(i, j, state, sentence, chart):
    if j < len(sentence) and state.rhs[state.dot] == sentence[j]:

        new_state = State(i, state.lhs, state.rhs, state.dot + 1, state.weight, state.backpointer + [sentence[j]], j + 1)
        add_state(chart[j + 1], new_state, [])


def attach(i, j, state, chart, agenda):
    for prev_state in chart[i].values():
        if not prev_state.is_complete and prev_state.rhs[prev_state.dot] == state.lhs:

            new_state = State(
                prev_state.index,
                prev_state.lhs,
                prev_state.rhs,
                prev_state.dot + 1,
                prev_state.weight + state.weight,
                prev_state.backpointer + [state],
                j
            )
            add_state(chart[j], new_state, agenda)


def sentence_to_chart(sentence, grammar):
    n = len(sentence)
    chart = [{} for _ in range(n + 1)]
    agenda = []

    for rule in grammar.get("ROOT", []):
        add_state(chart[0], State(0, "ROOT", rule.rhs, 0, rule.weight, end_idx=0), agenda)

    for j in range(n + 1):
        if j > 0:
            agenda = list(chart[j].values())
        
        while agenda:
            state = agenda.pop(0)
            
            if not state.is_complete:
                x = state.rhs[state.dot]
                if x in grammar:
                    predict(j, x, grammar, chart, agenda)
                else:
                    scan(state.index, j, state, sentence, chart)
            else:
                attach(state.index, j, state, chart, agenda)

    return chart


def build_tree_structure(state):
    if state.dot == 0:
        return []
    
    if len(state.backpointer) > 0 and isinstance(state.backpointer[-1], str):
        prev_state = State(state.index, state.lhs, state.rhs, state.dot - 1, 0, state.backpointer[:-1])
        return build_tree_structure(prev_state) + [state.backpointer[-1]]
    
    if len(state.backpointer) > 0 and isinstance(state.backpointer[-1], State):
        completed_child = state.backpointer[-1]
        prev_state = State(state.index, state.lhs, state.rhs, state.dot - 1, 0, state.backpointer[:-1])
        return build_tree_structure(prev_state) + [(completed_child.lhs, build_tree_structure(completed_child))]
    
    return []

def format_tree(node, current_indent=0):
    if isinstance(node, str): return node
    
    lhs, children = node
    
    if len(children) == 1:
        lhs_str = f"({lhs} "
        child_indent = current_indent + len(lhs_str)
        return f"{lhs_str}{format_tree(children[0], child_indent)})"
    else:
        lhs_str = f"({lhs} "
        child_indent = current_indent + len(lhs_str)
        formatted_children = [format_tree(children[0], child_indent)]
        for child in children[1:]:
            formatted_children.append("\n" + " " * child_indent + format_tree(child, child_indent))
        return lhs_str + "".join(formatted_children) + ")"

def get_all_spans(state):
    
    spans = []
    if state.is_complete:
        spans.append((state.lhs, state.index, state.end_idx))
    
    for child in state.backpointer:
        if isinstance(child, State):
            spans.extend(get_all_spans(child))
            
    return spans

def chart_to_tree(chart, n):
    best_state = None
    for state in chart[n].values():
        if state.lhs == "ROOT" and state.is_complete and state.index == 0:
            if best_state is None or state.weight < best_state.weight:
                best_state = state
                
    if best_state:
        tree_tuple = (best_state.lhs, build_tree_structure(best_state))

        return format_tree(tree_tuple), best_state.weight, best_state
    return None, None, None


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: parse.py grammar_file sentence_file")
        sys.exit(1)

    grammar = parse_grammar(sys.argv[1])
    sentences = parse_sentences(sys.argv[2])

    for sent in sentences:
        chart = sentence_to_chart(sent, grammar)
        tree_str, best_weight, best_state = chart_to_tree(chart, len(sent))
        
        if tree_str:
            probability = 2 ** (-best_weight)
            print(tree_str)
            print(f"{best_weight}")
            print(f"Probability: {probability:.5e}")
            
            print("Spans:")
            spans = get_all_spans(best_state)
            
            spans.sort(key=lambda x: (x[1], -x[2]))
            
            for lhs, start, end in spans:
                print(f"{lhs} [{start}, {end}]")
            print()
            
        else:
            print("NONE\n")