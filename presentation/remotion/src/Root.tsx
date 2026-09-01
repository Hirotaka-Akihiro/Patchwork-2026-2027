import React from 'react';
import { Composition, Sequence } from 'remotion';
import { Slide01_Title } from './slides/Slide01_Title';
import { Slide02_Problem } from './slides/Slide02_Problem';
import { Slide03_PriorArt } from './slides/Slide03_PriorArt';
import { Slide04_Literature } from './slides/Slide04_Literature';
import { Slide05_ComplexChallenge } from './slides/Slide05_ComplexChallenge';
import { Slide06_Architecture } from './slides/Slide06_Architecture';
import { Slide07_POCFeasibility } from './slides/Slide07_POCFeasibility';
import { Slide08_EvaluationRisks } from './slides/Slide08_EvaluationRisks';
import { Slide09_WorkDivision } from './slides/Slide09_WorkDivision';
import { Slide10_EthicsLegal } from './slides/Slide10_EthicsLegal';

const SLIDE_DURATION = 150; // 5 seconds per slide at 30fps

export const FullPresentation: React.FC = () => {
  const slides = [
    Slide01_Title,
    Slide02_Problem,
    Slide03_PriorArt,
    Slide04_Literature,
    Slide05_ComplexChallenge,
    Slide06_Architecture,
    Slide07_POCFeasibility,
    Slide08_EvaluationRisks,
    Slide09_WorkDivision,
    Slide10_EthicsLegal,
  ];

  return (
    <>
      {slides.map((SlideComp, idx) => (
        <Sequence
          key={idx}
          from={idx * SLIDE_DURATION}
          durationInFrames={SLIDE_DURATION}
        >
          <SlideComp />
        </Sequence>
      ))}
    </>
  );
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      {/* Full 10-Slide Sequenced Presentation */}
      <Composition
        id="FullPresentation"
        component={FullPresentation}
        durationInFrames={SLIDE_DURATION * 10}
        fps={30}
        width={1920}
        height={1080}
      />

      {/* Individual Slide Compositions */}
      <Composition id="Slide01-Title" component={Slide01_Title} durationInFrames={SLIDE_DURATION} fps={30} width={1920} height={1080} />
      <Composition id="Slide02-Problem" component={Slide02_Problem} durationInFrames={SLIDE_DURATION} fps={30} width={1920} height={1080} />
      <Composition id="Slide03-PriorArt" component={Slide03_PriorArt} durationInFrames={SLIDE_DURATION} fps={30} width={1920} height={1080} />
      <Composition id="Slide04-Literature" component={Slide04_Literature} durationInFrames={SLIDE_DURATION} fps={30} width={1920} height={1080} />
      <Composition id="Slide05-ComplexChallenge" component={Slide05_ComplexChallenge} durationInFrames={SLIDE_DURATION} fps={30} width={1920} height={1080} />
      <Composition id="Slide06-Architecture" component={Slide06_Architecture} durationInFrames={SLIDE_DURATION} fps={30} width={1920} height={1080} />
      <Composition id="Slide07-POCFeasibility" component={Slide07_POCFeasibility} durationInFrames={SLIDE_DURATION} fps={30} width={1920} height={1080} />
      <Composition id="Slide08-EvaluationRisks" component={Slide08_EvaluationRisks} durationInFrames={SLIDE_DURATION} fps={30} width={1920} height={1080} />
      <Composition id="Slide09-WorkDivision" component={Slide09_WorkDivision} durationInFrames={SLIDE_DURATION} fps={30} width={1920} height={1080} />
      <Composition id="Slide10-EthicsLegal" component={Slide10_EthicsLegal} durationInFrames={SLIDE_DURATION} fps={30} width={1920} height={1080} />
    </>
  );
};
