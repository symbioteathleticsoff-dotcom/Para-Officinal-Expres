"""Run the diagnostic or independently supplied 50-order evaluation offline."""
import argparse
from pathlib import Path

import generalization_eval as evaluation
from conversational_accuracy import ConversationalAccuracy
from generalization_language import GeneralizationInterpreter


def make_engine(index, use_lists, use_natural):
    if use_natural:
        return ConversationalAccuracy(index)
    return GeneralizationInterpreter(index,use_lists=use_lists,use_natural=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs',type=Path,default=evaluation.INPUT)
    parser.add_argument('--answers',type=Path,default=evaluation.KEY)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--compare-structured',action='store_true')
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    evaluation.OUT = args.output
    evaluation.INPUT = args.inputs
    evaluation.KEY = args.answers
    evaluation.ARMS = {'conversational':(True,True,True)}
    if args.compare_structured:
        evaluation.ARMS['frozen_structured'] = (True,False,False)
    evaluation.GeneralizationInterpreter = make_engine
    evaluation.main()


if __name__ == '__main__':
    main()
