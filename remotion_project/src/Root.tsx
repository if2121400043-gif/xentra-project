import React from 'react';
import { Composition } from 'remotion';
import { MainVideo } from './MainVideo';
import scriptData from '../../workspace/04_script.json';

export const RemotionRoot: React.FC = () => {
  const totalFrames = scriptData?.total_frames || 900;

  return (
    <>
      <Composition
        id="MainVideo"
        component={MainVideo}
        durationInFrames={totalFrames}
        fps={30}
        width={1080}
        height={1920}
      />
    </>
  );
};